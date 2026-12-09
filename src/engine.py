"""Core execution engine for SEC EDGAR 8-K/10-K/13F/Form 4 & XBRL Radar."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from typing import Any, Callable, Dict, List, Mapping, Optional, Sequence, Tuple

from src.billing import (
    BillingLedger,
    EVENT_ACTOR_START,
    EVENT_FILING_SIGNAL_EMITTED,
    EVENT_SEC_EDGAR_QUERY,
    EVENT_XBRL_COMPANYFACTS_LOOKUP,
)
from src.fetcher import FetchError, HttpNotFoundError, SafeHttpFetcher
from src.models import (
    FilingSignal,
    FORM_MATERIALITY_BASE,
    HIGH_MATERIALITY_8K_ITEMS,
    RadarConfig,
    RadarRunResult,
    XbrlCompanySnapshot,
    normalize_cik,
    normalize_ticker,
)
from src.sources import (
    COMPANY_TICKERS_URL,
    build_efts_search_url,
    build_submissions_url,
    build_xbrl_companyfacts_url,
    parse_company_tickers_payload,
    parse_efts_payload,
    parse_submissions_payload,
    parse_xbrl_companyfacts_payload,
)

CRITICAL_8K_ITEMS = frozenset({"1.03", "1.05", "4.02", "5.01"})
ELEVATED_8K_ITEMS = frozenset({"1.01", "1.02", "2.01", "2.02", "3.01", "4.01", "5.02"})


def _parse_iso_date(date_str: str) -> Optional[datetime]:
    cleaned = (date_str or "").strip()[:10]
    if not cleaned:
        return None
    try:
        return datetime.strptime(cleaned, "%Y-%m-%d").replace(tzinfo=timezone.utc)
    except ValueError:
        return None


def compute_materiality_score(
    record: Mapping[str, Any], reference_dt: datetime
) -> Tuple[float, str]:
    """Score SEC filing materiality from 0-100 based on form, 8-K item codes, recency, and XBRL."""
    form = str(record.get("form") or "").upper()
    score = FORM_MATERIALITY_BASE.get(form, 52.0)

    eight_k_items = record.get("eight_k_items") or []
    if any(code in CRITICAL_8K_ITEMS for code in eight_k_items):
        score += 18.0
    elif any(code in ELEVATED_8K_ITEMS for code in eight_k_items):
        score += 12.0
    elif any(code in HIGH_MATERIALITY_8K_ITEMS for code in eight_k_items):
        score += 8.0

    filed_dt = _parse_iso_date(str(record.get("filing_date") or ""))
    if filed_dt is not None:
        age_days = max(0, (reference_dt - filed_dt).days)
        if age_days <= 3:
            score += 14.0
        elif age_days <= 14:
            score += 10.0
        elif age_days <= 30:
            score += 6.0
        elif age_days <= 90:
            score += 2.0

    if record.get("is_inline_xbrl") or record.get("is_xbrl"):
        score += 4.0

    bounded = round(max(0.0, min(100.0, score)), 1)
    if bounded >= 80.0:
        tier = "critical"
    elif bounded >= 60.0:
        tier = "high"
    elif bounded >= 40.0:
        tier = "medium"
    else:
        tier = "low"
    return bounded, tier


def compute_relevance_score(
    record: Mapping[str, Any], search_terms: Sequence[str]
) -> Tuple[float, List[str]]:
    """Compute 0-100 keyword relevance score across corporate filing fields."""
    if not search_terms:
        return 70.0, []

    haystack = " ".join(
        [
            str(record.get("ticker") or ""),
            str(record.get("company_name") or ""),
            str(record.get("form") or ""),
            str(record.get("eight_k_items_summary") or ""),
            str(record.get("primary_doc_description") or ""),
            str(record.get("sic_description") or ""),
        ]
    ).lower()

    matched: List[str] = []
    for term in search_terms:
        lowered = term.lower()
        if lowered in haystack:
            matched.append(term)
            continue
        tokens = [tok for tok in lowered.split() if len(tok) >= 3]
        if tokens and all(tok in haystack for tok in tokens):
            matched.append(term)

    if not matched:
        return 30.0, []

    ratio = len(matched) / max(1, len(search_terms))
    score = 55.0 + 45.0 * ratio
    return round(min(100.0, score), 1), matched


def _summarize_xbrl_highlights(snapshot: XbrlCompanySnapshot) -> Dict[str, Any]:
    highlights: Dict[str, Any] = {}
    for key in (
        "revenue",
        "operating_income",
        "net_income",
        "assets",
        "cash_and_equivalents",
        "eps_diluted",
    ):
        metric = snapshot.metrics.get(key)
        if metric is None:
            continue
        highlights[key] = {
            "value": metric.value,
            "unit": metric.unit,
            "end_date": metric.end_date,
            "form": metric.form,
            "yoy_change_pct": metric.yoy_change_pct,
        }
    return highlights


def _format_compact_number(value: float, unit: str) -> str:
    if unit == "USD/shares":
        return f"${value:,.2f}/sh"
    if unit == "USD":
        abs_v = abs(value)
        if abs_v >= 1_000_000_000:
            return f"${value / 1_000_000_000:,.2f}B"
        if abs_v >= 1_000_000:
            return f"${value / 1_000_000:,.2f}M"
        return f"${value:,.0f}"
    return f"{value:,.0f} {unit}".strip()


def render_sec_filing_brief(
    run_timestamp: str,
    config: RadarConfig,
    signals: Sequence[FilingSignal],
    xbrl_snapshots: Sequence[XbrlCompanySnapshot],
    billing: Mapping[str, Any],
    warnings: Sequence[str],
) -> str:
    """Render executive SEC_FILING_BRIEF.md Markdown report."""
    lines: List[str] = [
        "# SEC EDGAR Corporate Filing & XBRL Intelligence Brief",
        "",
        f"- **Generated (UTC):** `{run_timestamp}`",
        f"- **Tickers:** {', '.join(config.tickers) if config.tickers else '_(All EFTS / Resolved)_'}",
        f"- **Forms Monitored:** {', '.join(config.forms)}",
        f"- **Lookback Window:** `{config.lookback_days} days`" if config.lookback_days > 0 else "- **Lookback Window:** `All recent submissions`",
        f"- **Returned Signals:** `{len(signals)}` | **XBRL Snapshots:** `{len(xbrl_snapshots)}` | **PPE Charge:** `${billing.get('total_usd', 0.0):.4f}`",
        "",
    ]

    if warnings:
        lines.append("## Run Warnings")
        lines.append("")
        for warn in warnings:
            lines.append(f"- {warn}")
        lines.append("")

    if xbrl_snapshots:
        lines.extend(
            [
                "## US-GAAP XBRL Company Fundamentals",
                "",
                "| Ticker | Company | CIK | Revenue | Net Income | Operating Income | Cash & Equivalents |",
                "| --- | --- | --- | --- | --- | --- | --- |",
            ]
        )
        for snap in xbrl_snapshots:
            rev = snap.metrics.get("revenue")
            ni = snap.metrics.get("net_income")
            oi = snap.metrics.get("operating_income")
            cash = snap.metrics.get("cash_and_equivalents")

            def _fmt(m: Any) -> str:
                if m is None:
                    return "—"
                text = _format_compact_number(m.value, m.unit)
                if m.yoy_change_pct is not None:
                    sign = "+" if m.yoy_change_pct >= 0 else ""
                    text += f" ({sign}{m.yoy_change_pct:.1f}% YoY)"
                return text

            lines.append(
                f"| `{snap.ticker or '—'}` | {snap.entity_name} | `{snap.cik}` | "
                f"{_fmt(rev)} | {_fmt(ni)} | {_fmt(oi)} | {_fmt(cash)} |"
            )
        lines.append("")

    lines.append("## Prioritized SEC EDGAR Filing Signals")
    lines.append("")
    if not signals:
        lines.append("_No matching SEC EDGAR filings were found for the current filters._")
    else:
        lines.append(
            "| Tier | Score | Form | Ticker | Company | Filing Date | 8-K Items / Context | Official Filing |"
        )
        lines.append("| --- | ---: | --- | --- | --- | --- | --- | --- |")
        for sig in signals:
            context = sig.eight_k_items_summary or sig.primary_doc_description or sig.sic_description or "—"
            context = context.replace("|", "/")
            company_safe = (sig.company_name or "—").replace("|", "/")
            link = f"[SEC Filing]({sig.official_url})" if sig.official_url else "—"
            lines.append(
                f"| `{sig.urgency_tier.upper()}` | `{sig.priority_score:.1f}` | `{sig.form}` | "
                f"`{sig.ticker or '—'}` | {company_safe} | `{sig.filing_date}` | {context} | {link} |"
            )

    lines.extend(
        [
            "",
            "---",
            "_Compliance Note: Generated strictly from official US SEC EDGAR public JSON APIs (`www.sec.gov`, `data.sec.gov`, `efts.sec.gov`) under Zero-PII scrubbing and DNS-pinned SSRF controls._",
            "",
        ]
    )
    return "\n".join(lines)


class RadarEngine:
    """Orchestrates SEC EDGAR ticker resolution, submissions, EFTS search, XBRL lookup, and PPE billing."""

    def __init__(
        self,
        fetcher: Optional[SafeHttpFetcher] = None,
        clock_fn: Optional[Callable[[], datetime]] = None,
    ) -> None:
        self._fetcher_override = fetcher
        self._clock_fn = clock_fn or (lambda: datetime.now(timezone.utc))

    def _get_fetcher(self, user_agent: str) -> SafeHttpFetcher:
        if self._fetcher_override is not None:
            return self._fetcher_override
        return SafeHttpFetcher(user_agent=user_agent)

    def run(
        self,
        config: RadarConfig,
        charge_callback: Optional[Callable[[str, int], None]] = None,
    ) -> RadarRunResult:
        now = self._clock_fn()
        run_timestamp = now.isoformat().replace("+00:00", "Z")
        ledger = BillingLedger(
            max_budget_usd=config.max_budget_usd,
            charge_callback=charge_callback,
        )
        warnings: List[str] = []
        fetcher = self._get_fetcher(config.user_agent)

        if not ledger.charge(EVENT_ACTOR_START, 1):
            warnings.append("PPE budget cap reached before actor-start.")
            brief = render_sec_filing_brief(
                run_timestamp, config, [], [], ledger.to_dict(), warnings
            )
            return RadarRunResult(
                run_timestamp=run_timestamp,
                query_summary=self._query_summary(config, []),
                total_scanned=0,
                total_returned=0,
                signals=[],
                xbrl_snapshots=[],
                billing=ledger.to_dict(),
                markdown_brief=brief,
                warnings=warnings,
            )

        start_date: Optional[str] = None
        end_date: Optional[str] = None
        if config.lookback_days > 0:
            start_dt = now - timedelta(days=config.lookback_days)
            start_date = start_dt.strftime("%Y-%m-%d")
            end_date = now.strftime("%Y-%m-%d")

        ticker_to_cik: Dict[str, Tuple[str, str]] = {}
        cik_to_ticker: Dict[str, Tuple[str, str]] = {}
        resolved_ciks: List[str] = list(config.ciks)

        # 1. Resolve tickers via official company_tickers.json when tickers are provided
        if config.tickers:
            if ledger.charge(EVENT_SEC_EDGAR_QUERY, 1):
                try:
                    tickers_payload = fetcher.get_json(COMPANY_TICKERS_URL)
                    ticker_to_cik, cik_to_ticker = parse_company_tickers_payload(
                        tickers_payload
                    )
                    for ticker in config.tickers:
                        match = ticker_to_cik.get(ticker)
                        if match:
                            cik10 = match[0]
                            if cik10 not in resolved_ciks:
                                resolved_ciks.append(cik10)
                        else:
                            warnings.append(f"Ticker '{ticker}' not found in SEC company_tickers.json.")
                except FetchError as exc:
                    warnings.append(f"SEC company_tickers lookup failed: {exc}")
            else:
                warnings.append("PPE budget cap reached before company_tickers lookup.")

        target_ciks = resolved_ciks[: config.max_companies]
        raw_records: List[Dict[str, Any]] = []

        # 2. Query Submissions API for resolved CIKs
        if "submissions" in config.sources and target_ciks:
            for cik10 in target_ciks:
                if not ledger.charge(EVENT_SEC_EDGAR_QUERY, 1):
                    warnings.append("PPE budget cap reached during submissions scan.")
                    break
                ticker_hint = cik_to_ticker.get(cik10, ("", ""))[0]
                try:
                    sub_payload = fetcher.get_json(build_submissions_url(cik10))
                    sub_records = parse_submissions_payload(
                        sub_payload,
                        forms_filter=config.forms,
                        eight_k_items_filter=config.eight_k_items,
                        start_date=start_date,
                        end_date=end_date,
                        ticker_hint=ticker_hint,
                    )
                    raw_records.extend(sub_records)
                except HttpNotFoundError:
                    warnings.append(f"No SEC submissions found for CIK {cik10}.")
                except FetchError as exc:
                    warnings.append(f"Submissions query failed for CIK {cik10}: {exc}")

        # 3. Query EFTS full-text search if requested (or when no tickers/CIKs supplied)
        should_query_efts = "efts" in config.sources and (
            bool(config.search_terms) or not target_ciks
        )
        if should_query_efts:
            efts_query = " ".join(config.search_terms).strip()
            for page_idx in range(config.max_pages_per_source):
                if not ledger.charge(EVENT_SEC_EDGAR_QUERY, 1):
                    warnings.append("PPE budget cap reached during EFTS search.")
                    break
                from_offset = page_idx * 100
                url = build_efts_search_url(
                    query=efts_query,
                    forms=config.forms,
                    start_date=start_date,
                    end_date=end_date,
                    from_offset=from_offset,
                )
                try:
                    efts_payload = fetcher.get_json(url)
                    hits = parse_efts_payload(
                        efts_payload,
                        cik_to_ticker=cik_to_ticker,
                        forms_filter=config.forms,
                        eight_k_items_filter=config.eight_k_items,
                    )
                    raw_records.extend(hits)
                    if len(hits) < 100:
                        break
                except FetchError as exc:
                    warnings.append(f"EFTS search failed (page {page_idx + 1}): {exc}")
                    break

        # 4. Collect unique CIKs for XBRL CompanyFacts enrichment
        xbrl_ciks: List[str] = []
        for c in target_ciks:
            if c not in xbrl_ciks:
                xbrl_ciks.append(c)
        for rec in raw_records:
            c = str(rec.get("cik") or "")
            if c and c not in xbrl_ciks:
                xbrl_ciks.append(c)
        xbrl_ciks = xbrl_ciks[: config.max_companies]

        xbrl_snapshots: List[XbrlCompanySnapshot] = []
        xbrl_by_cik: Dict[str, XbrlCompanySnapshot] = {}
        if (
            config.include_xbrl_facts
            and "xbrl_companyfacts" in config.sources
            and xbrl_ciks
        ):
            for cik10 in xbrl_ciks:
                if not ledger.charge(EVENT_XBRL_COMPANYFACTS_LOOKUP, 1):
                    warnings.append("PPE budget cap reached during XBRL companyfacts lookup.")
                    break
                ticker_hint = cik_to_ticker.get(cik10, ("", ""))[0]
                try:
                    facts_payload = fetcher.get_json(build_xbrl_companyfacts_url(cik10))
                    snap = parse_xbrl_companyfacts_payload(
                        facts_payload, ticker_hint=ticker_hint
                    )
                    if snap is not None:
                        xbrl_snapshots.append(snap)
                        xbrl_by_cik[cik10] = snap
                except HttpNotFoundError:
                    warnings.append(f"No XBRL companyfacts found for CIK {cik10}.")
                except FetchError as exc:
                    warnings.append(f"XBRL companyfacts failed for CIK {cik10}: {exc}")

        # 5. Deduplicate, score, rank, and emit signals within PPE budget
        deduped: Dict[Tuple[str, str], Dict[str, Any]] = {}
        for rec in raw_records:
            cik10 = str(rec.get("cik") or "")
            accn = str(rec.get("accession_number") or "")
            key = (cik10, accn)
            if key not in deduped:
                deduped[key] = rec
            else:
                # Prefer submissions record when both submissions & efts returned same accession
                if deduped[key].get("source") != "submissions" and rec.get("source") == "submissions":
                    deduped[key] = rec

        scored: List[FilingSignal] = []
        for rec in deduped.values():
            cik10 = str(rec.get("cik") or "")
            accn = str(rec.get("accession_number") or "")
            mat_score, tier = compute_materiality_score(rec, now)
            rel_score, matched_kw = compute_relevance_score(rec, config.search_terms)
            priority_score = round(0.65 * mat_score + 0.35 * rel_score, 1)

            snap = xbrl_by_cik.get(cik10)
            xbrl_highlights = _summarize_xbrl_highlights(snap) if snap else {}
            ticker = str(rec.get("ticker") or (snap.ticker if snap else "") or "")

            scored.append(
                FilingSignal(
                    signal_id=f"{cik10}:{accn}",
                    source=str(rec.get("source") or "submissions"),
                    cik=cik10,
                    ticker=ticker,
                    company_name=str(rec.get("company_name") or ""),
                    form=str(rec.get("form") or ""),
                    accession_number=accn,
                    filing_date=str(rec.get("filing_date") or ""),
                    report_date=str(rec.get("report_date") or ""),
                    primary_document=str(rec.get("primary_document") or ""),
                    primary_doc_description=str(rec.get("primary_doc_description") or ""),
                    eight_k_items=list(rec.get("eight_k_items") or []),
                    eight_k_items_summary=str(rec.get("eight_k_items_summary") or ""),
                    sic_code=str(rec.get("sic_code") or ""),
                    sic_description=str(rec.get("sic_description") or ""),
                    exchange=str(rec.get("exchange") or ""),
                    state_of_inc=str(rec.get("state_of_inc") or ""),
                    is_xbrl=bool(rec.get("is_xbrl", False)),
                    is_inline_xbrl=bool(rec.get("is_inline_xbrl", False)),
                    materiality_score=mat_score,
                    relevance_match_score=rel_score,
                    priority_score=priority_score,
                    urgency_tier=tier,
                    matched_keywords=matched_kw,
                    xbrl_highlights=xbrl_highlights,
                    official_url=str(rec.get("official_url") or ""),
                    index_url=str(rec.get("index_url") or ""),
                    zero_pii_verified=True,
                )
            )

        scored.sort(
            key=lambda s: (s.priority_score, s.materiality_score, s.filing_date),
            reverse=True,
        )

        capped = scored[: config.max_output_items]
        emitted: List[FilingSignal] = []
        for item in capped:
            if not ledger.charge(EVENT_FILING_SIGNAL_EMITTED, 1):
                warnings.append("PPE budget cap reached while emitting filing signals.")
                break
            emitted.append(item)

        billing_dict = ledger.to_dict()
        brief = render_sec_filing_brief(
            run_timestamp, config, emitted, xbrl_snapshots, billing_dict, warnings
        )

        return RadarRunResult(
            run_timestamp=run_timestamp,
            query_summary=self._query_summary(config, target_ciks),
            total_scanned=len(raw_records),
            total_returned=len(emitted),
            signals=emitted,
            xbrl_snapshots=xbrl_snapshots,
            billing=billing_dict,
            markdown_brief=brief,
            warnings=warnings,
        )

    def lookup_company_xbrl(
        self,
        ticker_or_cik: str,
        max_budget_usd: Optional[float] = None,
        user_agent: str = "",
    ) -> Dict[str, Any]:
        """Dedicated XBRL CompanyFacts lookup helper exposed to MCP tool."""
        config = RadarConfig.from_input(
            {"userAgent": user_agent, "maxBudgetUsd": max_budget_usd}
        )
        ledger = BillingLedger(max_budget_usd=config.max_budget_usd)
        fetcher = self._get_fetcher(config.user_agent)

        if not ledger.charge(EVENT_ACTOR_START, 1):
            raise RuntimeError("PPE budget cap exceeded before actor-start.")

        raw = (ticker_or_cik or "").strip()
        if not raw:
            raise ValueError("Missing ticker or CIK identifier.")

        cik10 = normalize_cik(raw) if raw.isdigit() or raw.upper().startswith("CIK") else None
        ticker_hint = ""
        if cik10 is None:
            ticker_hint = normalize_ticker(raw)
            if not ledger.charge(EVENT_SEC_EDGAR_QUERY, 1):
                raise RuntimeError("PPE budget cap exceeded during ticker resolution.")
            tickers_payload = fetcher.get_json(COMPANY_TICKERS_URL)
            by_ticker, _ = parse_company_tickers_payload(tickers_payload)
            match = by_ticker.get(ticker_hint)
            if not match:
                raise LookupError(f"Ticker '{ticker_hint}' not found in SEC company_tickers.json.")
            cik10 = match[0]

        if not ledger.charge(EVENT_XBRL_COMPANYFACTS_LOOKUP, 1):
            raise RuntimeError("PPE budget cap exceeded before XBRL companyfacts lookup.")

        payload = fetcher.get_json(build_xbrl_companyfacts_url(cik10))
        snapshot = parse_xbrl_companyfacts_payload(payload, ticker_hint=ticker_hint)
        if snapshot is None:
            raise LookupError(f"No XBRL companyfacts available for CIK {cik10}.")

        return {
            "snapshot": snapshot.to_dict(),
            "billing": ledger.to_dict(),
        }

    @staticmethod
    def _query_summary(
        config: RadarConfig, resolved_ciks: Sequence[str]
    ) -> Dict[str, Any]:
        return {
            "tickers": list(config.tickers),
            "resolved_ciks": list(resolved_ciks),
            "query": config.query,
            "keywords": list(config.keywords),
            "forms": list(config.forms),
            "eight_k_items": list(config.eight_k_items),
            "sources": list(config.sources),
            "lookback_days": config.lookback_days,
            "include_xbrl_facts": config.include_xbrl_facts,
        }
