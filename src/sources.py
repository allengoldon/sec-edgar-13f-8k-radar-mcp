"""Official US SEC EDGAR JSON API adapters and Zero-PII normalizers."""

from __future__ import annotations

import re
import urllib.parse
from typing import Any, Dict, Iterable, List, Mapping, Optional, Sequence, Tuple

from src.models import (
    EIGHT_K_ITEM_DESCRIPTIONS,
    SOURCE_LABELS,
    XbrlCompanySnapshot,
    XbrlMetric,
    format_eight_k_items_summary,
    normalize_cik,
    normalize_form_code,
    normalize_ticker,
    parse_eight_k_items,
    scrub_pii_text,
)

COMPANY_TICKERS_URL: str = "https://www.sec.gov/files/company_tickers.json"
SUBMISSIONS_URL_TEMPLATE: str = "https://data.sec.gov/submissions/CIK{cik}.json"
XBRL_COMPANYFACTS_URL_TEMPLATE: str = (
    "https://data.sec.gov/api/xbrl/companyfacts/CIK{cik}.json"
)
EFTS_SEARCH_URL: str = "https://efts.sec.gov/LATEST/search-index"

_DISPLAY_NAME_SUFFIX_RE = re.compile(
    r"\s*\((?:[A-Z0-9.\-]{1,10}(?:,\s*[A-Z0-9.\-]{1,10})*)\)\s*\(CIK\s+\d+\)\s*$"
    r"|\s*\(CIK\s+\d+\)\s*$"
)
_DISPLAY_TICKER_RE = re.compile(r"\(([A-Z0-9.\-]{1,10})\)\s*\(CIK\s+\d+\)\s*$")

CANONICAL_XBRL_TAGS: Tuple[Tuple[str, str, Tuple[str, ...], Tuple[str, ...]], ...] = (
    (
        "revenue",
        "Revenue",
        ("us-gaap",),
        (
            "RevenueFromContractWithCustomerExcludingAssessedTax",
            "Revenues",
            "SalesRevenueNet",
            "RevenueFromContractWithCustomerIncludingAssessedTax",
        ),
    ),
    (
        "operating_income",
        "Operating Income",
        ("us-gaap",),
        ("OperatingIncomeLoss",),
    ),
    (
        "net_income",
        "Net Income",
        ("us-gaap",),
        ("NetIncomeLoss", "ProfitLoss"),
    ),
    (
        "assets",
        "Total Assets",
        ("us-gaap",),
        ("Assets",),
    ),
    (
        "liabilities",
        "Total Liabilities",
        ("us-gaap",),
        ("Liabilities",),
    ),
    (
        "cash_and_equivalents",
        "Cash & Equivalents",
        ("us-gaap",),
        (
            "CashAndCashEquivalentsAtCarryingValue",
            "CashCashEquivalentsRestrictedCashAndRestrictedCashEquivalents",
        ),
    ),
    (
        "stockholders_equity",
        "Stockholders Equity",
        ("us-gaap",),
        ("StockholdersEquity",),
    ),
    (
        "eps_diluted",
        "Diluted EPS",
        ("us-gaap",),
        ("EarningsPerShareDiluted",),
    ),
    (
        "shares_outstanding",
        "Common Shares Outstanding",
        ("dei", "us-gaap"),
        ("EntityCommonStockSharesOutstanding", "CommonStockSharesOutstanding"),
    ),
)


def build_submissions_url(cik10: str) -> str:
    normalized = normalize_cik(cik10)
    if not normalized:
        raise ValueError(f"Invalid CIK: {cik10!r}")
    return SUBMISSIONS_URL_TEMPLATE.format(cik=normalized)


def build_xbrl_companyfacts_url(cik10: str) -> str:
    normalized = normalize_cik(cik10)
    if not normalized:
        raise ValueError(f"Invalid CIK: {cik10!r}")
    return XBRL_COMPANYFACTS_URL_TEMPLATE.format(cik=normalized)


def build_efts_search_url(
    query: str,
    forms: Sequence[str] = (),
    start_date: Optional[str] = None,
    end_date: Optional[str] = None,
    from_offset: int = 0,
) -> str:
    params: Dict[str, str] = {}
    if query.strip():
        params["q"] = query.strip()
    if forms:
        params["forms"] = ",".join(forms)
    if start_date and end_date:
        params["dateRange"] = "custom"
        params["startdt"] = start_date
        params["enddt"] = end_date
    if from_offset > 0:
        params["from"] = str(from_offset)
    encoded = urllib.parse.urlencode(params)
    return f"{EFTS_SEARCH_URL}?{encoded}" if encoded else EFTS_SEARCH_URL


def build_sec_document_url(
    cik10: str, accession_number: str, primary_document: str = ""
) -> str:
    """Build official SEC Archives document URL from CIK, accession number, and doc path."""
    if not cik10 or not accession_number:
        return ""
    try:
        cik_int = str(int(cik10))
    except ValueError:
        return ""
    accn_clean = accession_number.replace("-", "").strip()
    if not accn_clean:
        return ""
    doc = primary_document.strip().lstrip("/")
    if doc:
        return f"https://www.sec.gov/Archives/edgar/data/{cik_int}/{accn_clean}/{doc}"
    return (
        f"https://www.sec.gov/Archives/edgar/data/{cik_int}/{accn_clean}/"
        f"{accession_number}-index.htm"
    )


def build_sec_index_url(cik10: str, accession_number: str) -> str:
    if not cik10 or not accession_number:
        return ""
    try:
        cik_int = str(int(cik10))
    except ValueError:
        return ""
    accn_clean = accession_number.replace("-", "").strip()
    if not accn_clean:
        return ""
    return (
        f"https://www.sec.gov/Archives/edgar/data/{cik_int}/{accn_clean}/"
        f"{accession_number}-index.htm"
    )


def parse_company_tickers_payload(
    payload: Any,
) -> Tuple[Dict[str, Tuple[str, str]], Dict[str, Tuple[str, str]]]:
    """Parse sec.gov/files/company_tickers.json into ticker->(cik10, title) and cik10->(ticker, title)."""
    by_ticker: Dict[str, Tuple[str, str]] = {}
    by_cik: Dict[str, Tuple[str, str]] = {}
    if not isinstance(payload, Mapping):
        return by_ticker, by_cik
    for entry in payload.values():
        if not isinstance(entry, Mapping):
            continue
        cik10 = normalize_cik(entry.get("cik_str"))
        ticker = normalize_ticker(entry.get("ticker"))
        title = scrub_pii_text(entry.get("title"), max_len=240)
        if not cik10:
            continue
        if ticker and ticker not in by_ticker:
            by_ticker[ticker] = (cik10, title)
        if cik10 not in by_cik:
            by_cik[cik10] = (ticker, title)
    return by_ticker, by_cik


def _form_matches_filter(form_code: str, forms_filter: Sequence[str]) -> bool:
    if not forms_filter:
        return True
    norm = normalize_form_code(form_code)
    if not norm:
        return False
    base = norm.split("/")[0].strip()
    for target in forms_filter:
        target_norm = normalize_form_code(target)
        if norm == target_norm or base == target_norm:
            return True
    return False


def parse_submissions_payload(
    payload: Any,
    forms_filter: Sequence[str] = (),
    eight_k_items_filter: Sequence[str] = (),
    start_date: Optional[str] = None,
    end_date: Optional[str] = None,
    ticker_hint: str = "",
    max_records: int = 100,
) -> List[Dict[str, Any]]:
    """Parse data.sec.gov/submissions/CIK{cik}.json into Zero-PII filing records."""
    if not isinstance(payload, Mapping):
        return []

    cik10 = normalize_cik(payload.get("cik")) or ""
    company_name = scrub_pii_text(payload.get("name"), max_len=240)
    raw_tickers = payload.get("tickers")
    ticker = normalize_ticker(
        raw_tickers[0] if isinstance(raw_tickers, list) and raw_tickers else ticker_hint
    )
    raw_exchanges = payload.get("exchanges")
    exchange = (
        scrub_pii_text(raw_exchanges[0], max_len=40)
        if isinstance(raw_exchanges, list) and raw_exchanges
        else ""
    )
    sic_code = scrub_pii_text(payload.get("sic"), max_len=16)
    sic_description = scrub_pii_text(payload.get("sicDescription"), max_len=160)
    state_of_inc = scrub_pii_text(payload.get("stateOfIncorporation"), max_len=16)

    filings = payload.get("filings")
    if not isinstance(filings, Mapping):
        return []
    recent = filings.get("recent")
    if not isinstance(recent, Mapping):
        return []

    accns = recent.get("accessionNumber") or []
    filing_dates = recent.get("filingDate") or []
    report_dates = recent.get("reportDate") or []
    forms = recent.get("form") or []
    items_list = recent.get("items") or []
    primary_docs = recent.get("primaryDocument") or []
    primary_descs = recent.get("primaryDocDescription") or []
    xbrl_flags = recent.get("isXBRL") or []
    ixbrl_flags = recent.get("isInlineXBRL") or []

    count = min(len(accns), len(forms), len(filing_dates))
    results: List[Dict[str, Any]] = []
    wanted_items = set(eight_k_items_filter)

    for idx in range(count):
        form = normalize_form_code(forms[idx])
        if not _form_matches_filter(form, forms_filter):
            continue

        filing_date = str(filing_dates[idx] or "").strip()
        if start_date and filing_date and filing_date < start_date:
            continue
        if end_date and filing_date and filing_date > end_date:
            continue

        raw_items = items_list[idx] if idx < len(items_list) else ()
        eight_k_items = list(parse_eight_k_items(raw_items))
        if wanted_items and not (set(eight_k_items) & wanted_items):
            continue

        accn = str(accns[idx] or "").strip()
        if not accn:
            continue
        report_date = (
            str(report_dates[idx] or "").strip() if idx < len(report_dates) else ""
        )
        primary_doc = (
            str(primary_docs[idx] or "").strip() if idx < len(primary_docs) else ""
        )
        primary_desc = (
            scrub_pii_text(primary_descs[idx], max_len=240)
            if idx < len(primary_descs)
            else ""
        )
        is_xbrl = bool(xbrl_flags[idx]) if idx < len(xbrl_flags) else False
        is_ixbrl = bool(ixbrl_flags[idx]) if idx < len(ixbrl_flags) else False

        results.append(
            {
                "source": "submissions",
                "cik": cik10,
                "ticker": ticker,
                "company_name": company_name,
                "form": form,
                "accession_number": accn,
                "filing_date": filing_date,
                "report_date": report_date,
                "primary_document": primary_doc,
                "primary_doc_description": primary_desc,
                "eight_k_items": eight_k_items,
                "eight_k_items_summary": format_eight_k_items_summary(eight_k_items),
                "sic_code": sic_code,
                "sic_description": sic_description,
                "exchange": exchange,
                "state_of_inc": state_of_inc,
                "is_xbrl": is_xbrl,
                "is_inline_xbrl": is_ixbrl,
                "official_url": build_sec_document_url(cik10, accn, primary_doc),
                "index_url": build_sec_index_url(cik10, accn),
            }
        )
        if len(results) >= max_records:
            break

    return results


def _extract_company_and_ticker_from_display(
    display_name: str,
) -> Tuple[str, str]:
    cleaned = scrub_pii_text(display_name, max_len=240)
    ticker_match = _DISPLAY_TICKER_RE.search(cleaned)
    ticker = ticker_match.group(1) if ticker_match else ""
    company = _DISPLAY_NAME_SUFFIX_RE.sub("", cleaned).strip()
    return company or cleaned, ticker


def parse_efts_payload(
    payload: Any,
    cik_to_ticker: Optional[Mapping[str, Tuple[str, str]]] = None,
    forms_filter: Sequence[str] = (),
    eight_k_items_filter: Sequence[str] = (),
) -> List[Dict[str, Any]]:
    """Parse efts.sec.gov/LATEST/search-index JSON hits into Zero-PII filing records."""
    if not isinstance(payload, Mapping):
        return []
    hits_obj = payload.get("hits")
    if not isinstance(hits_obj, Mapping):
        return []
    hits = hits_obj.get("hits")
    if not isinstance(hits, list):
        return []

    wanted_items = set(eight_k_items_filter)
    results: List[Dict[str, Any]] = []

    for hit in hits:
        if not isinstance(hit, Mapping):
            continue
        source = hit.get("_source")
        if not isinstance(source, Mapping):
            continue

        raw_ciks = source.get("ciks") or []
        cik10 = normalize_cik(raw_ciks[0]) if isinstance(raw_ciks, list) and raw_ciks else ""
        if not cik10:
            continue

        root_forms = source.get("root_forms") or []
        raw_form = (
            root_forms[0]
            if isinstance(root_forms, list) and root_forms
            else source.get("form")
        )
        form = normalize_form_code(raw_form)
        if not _form_matches_filter(form, forms_filter):
            continue

        eight_k_items = list(parse_eight_k_items(source.get("items")))
        if wanted_items and not (set(eight_k_items) & wanted_items):
            continue

        accn = str(source.get("adsh") or "").strip()
        if not accn:
            continue

        raw_id = str(hit.get("_id") or "")
        primary_doc = raw_id.split(":", 1)[1].strip() if ":" in raw_id else ""

        display_names = source.get("display_names") or []
        raw_display = (
            str(display_names[0])
            if isinstance(display_names, list) and display_names
            else ""
        )
        company_name, parsed_ticker = _extract_company_and_ticker_from_display(
            raw_display
        )
        ticker = parsed_ticker
        if cik_to_ticker and cik10 in cik_to_ticker:
            mapped_ticker, mapped_title = cik_to_ticker[cik10]
            if mapped_ticker:
                ticker = mapped_ticker
            if mapped_title and not company_name:
                company_name = mapped_title

        sics = source.get("sics") or []
        sic_code = str(sics[0]).strip() if isinstance(sics, list) and sics else ""
        inc_states = source.get("inc_states") or []
        state_of_inc = (
            str(inc_states[0]).strip()
            if isinstance(inc_states, list) and inc_states
            else ""
        )
        file_desc = scrub_pii_text(
            source.get("file_description") or source.get("file_type") or "",
            max_len=240,
        )

        results.append(
            {
                "source": "efts",
                "cik": cik10,
                "ticker": ticker,
                "company_name": company_name,
                "form": form,
                "accession_number": accn,
                "filing_date": str(source.get("file_date") or "").strip(),
                "report_date": str(source.get("period_ending") or "").strip(),
                "primary_document": primary_doc,
                "primary_doc_description": file_desc,
                "eight_k_items": eight_k_items,
                "eight_k_items_summary": format_eight_k_items_summary(eight_k_items),
                "sic_code": sic_code,
                "sic_description": "",
                "exchange": "",
                "state_of_inc": state_of_inc,
                "is_xbrl": False,
                "is_inline_xbrl": False,
                "official_url": build_sec_document_url(cik10, accn, primary_doc),
                "index_url": build_sec_index_url(cik10, accn),
            }
        )

    return results


def _pick_preferred_unit(units_map: Mapping[str, Any]) -> Tuple[str, List[Mapping[str, Any]]]:
    for preferred in ("USD", "USD/shares", "shares"):
        entries = units_map.get(preferred)
        if isinstance(entries, list) and entries:
            return preferred, [e for e in entries if isinstance(e, Mapping)]
    for unit_name, entries in units_map.items():
        if isinstance(entries, list) and entries:
            return str(unit_name), [e for e in entries if isinstance(e, Mapping)]
    return "", []


def _parse_iso_days_span(entry: Mapping[str, Any]) -> Optional[int]:
    start_s = str(entry.get("start") or "").strip()[:10]
    end_s = str(entry.get("end") or "").strip()[:10]
    if not start_s or not end_s:
        return None
    try:
        from datetime import date

        d1 = date.fromisoformat(start_s)
        d2 = date.fromisoformat(end_s)
        return (d2 - d1).days
    except ValueError:
        return None


def _extract_latest_metric(
    canonical_key: str,
    friendly_label: str,
    tag_name: str,
    concept_obj: Mapping[str, Any],
) -> Optional[XbrlMetric]:
    units_map = concept_obj.get("units")
    if not isinstance(units_map, Mapping):
        return None
    unit_name, entries = _pick_preferred_unit(units_map)
    if not entries:
        return None

    # Prefer authoritative 10-K / 10-Q observations with numeric values and end dates
    filtered: List[Mapping[str, Any]] = []
    for entry in entries:
        val = entry.get("val")
        if not isinstance(val, (int, float)) or isinstance(val, bool):
            continue
        form = str(entry.get("form") or "").upper()
        if form in ("10-K", "10-K/A", "10-Q", "10-Q/A", "20-F", "40-F"):
            filtered.append(entry)
    candidates = filtered if filtered else [
        e for e in entries
        if isinstance(e.get("val"), (int, float)) and not isinstance(e.get("val"), bool)
    ]
    if not candidates:
        return None

    def _sort_key(item: Mapping[str, Any]) -> Tuple[str, int, str, int]:
        is_annual = 1 if str(item.get("fp") or "").upper() == "FY" else 0
        has_frame = 1 if item.get("frame") else 0
        return (
            str(item.get("end") or ""),
            has_frame,
            str(item.get("filed") or ""),
            is_annual,
        )

    candidates.sort(key=_sort_key)
    latest = candidates[-1]
    latest_val = float(latest["val"])
    latest_fy = latest.get("fy")
    latest_fp = str(latest.get("fp") or "")
    latest_span = _parse_iso_days_span(latest)

    prior_val: Optional[float] = None
    yoy_pct: Optional[float] = None
    if isinstance(latest_fy, int) and latest_fp:
        prior_matches = []
        for e in candidates:
            if e.get("fy") != latest_fy - 1 or str(e.get("fp") or "") != latest_fp:
                continue
            if latest_span is not None:
                e_span = _parse_iso_days_span(e)
                if e_span is not None and abs(e_span - latest_span) > 20:
                    continue
            prior_matches.append(e)
        if prior_matches:
            prior_val = float(prior_matches[-1]["val"])
            if prior_val != 0.0:
                yoy_pct = round(((latest_val - prior_val) / abs(prior_val)) * 100.0, 2)

    return XbrlMetric(
        tag=tag_name,
        label=friendly_label or scrub_pii_text(concept_obj.get("label"), max_len=120),
        unit=unit_name,
        value=latest_val,
        end_date=str(latest.get("end") or ""),
        fiscal_year=latest_fy if isinstance(latest_fy, int) else None,
        fiscal_period=latest_fp,
        form=str(latest.get("form") or ""),
        filed_date=str(latest.get("filed") or ""),
        prior_value=prior_val,
        yoy_change_pct=yoy_pct,
    )


def parse_xbrl_companyfacts_payload(
    payload: Any,
    ticker_hint: str = "",
) -> Optional[XbrlCompanySnapshot]:
    """Extract canonical US-GAAP & DEI XBRL fundamentals from data.sec.gov companyfacts."""
    if not isinstance(payload, Mapping):
        return None
    cik10 = normalize_cik(payload.get("cik"))
    if not cik10:
        return None
    entity_name = scrub_pii_text(payload.get("entityName"), max_len=240)
    facts_root = payload.get("facts")
    if not isinstance(facts_root, Mapping):
        return XbrlCompanySnapshot(
            cik=cik10,
            entity_name=entity_name,
            ticker=normalize_ticker(ticker_hint),
            metrics={},
            source_url=build_xbrl_companyfacts_url(cik10),
        )

    metrics: Dict[str, XbrlMetric] = {}
    for canonical_key, label, taxonomies, tag_candidates in CANONICAL_XBRL_TAGS:
        best_metric: Optional[XbrlMetric] = None
        for taxonomy in taxonomies:
            tax_map = facts_root.get(taxonomy)
            if not isinstance(tax_map, Mapping):
                continue
            for tag_name in tag_candidates:
                concept_obj = tax_map.get(tag_name)
                if not isinstance(concept_obj, Mapping):
                    continue
                metric = _extract_latest_metric(
                    canonical_key, label, tag_name, concept_obj
                )
                if metric is not None:
                    if best_metric is None or (metric.end_date, metric.filed_date) > (
                        best_metric.end_date,
                        best_metric.filed_date,
                    ):
                        best_metric = metric
        if best_metric is not None:
            metrics[canonical_key] = best_metric

    return XbrlCompanySnapshot(
        cik=cik10,
        entity_name=entity_name,
        ticker=normalize_ticker(ticker_hint),
        metrics=metrics,
        source_url=build_xbrl_companyfacts_url(cik10),
    )


def get_supported_sources_catalog() -> Dict[str, Any]:
    """Return official SEC EDGAR endpoint metadata, compliance policies, and DevPulse links."""
    return {
        "official_endpoints": dict(SOURCE_LABELS),
        "supported_forms": [
            "8-K",
            "10-K",
            "10-Q",
            "13F-HR",
            "4",
            "S-1",
            "DEF 14A",
            "SC 13D",
            "SC 13G",
        ],
        "eight_k_items": dict(EIGHT_K_ITEM_DESCRIPTIONS),
        "compliance": {
            "official_json_apis_only": True,
            "zero_pii_policy": (
                "Corporate public filings only; drops registrant addresses, phone numbers, "
                "and individual flags; scrubs emails, phones, postal codes, and honorific names."
            ),
            "ssrf_protection": (
                "DNS-pinned HTTPS port 443 allowlist restricted to www.sec.gov, data.sec.gov, "
                "and efts.sec.gov; blocks private/loopback/CGNAT/link-local/IMDS IPs and redirects."
            ),
            "rate_limiting": "Deterministic <= 8 requests/sec spacing + 429/5xx Retry-After backoff.",
            "user_agent_policy": "Descriptive SEC Fair Access User-Agent header sent on all requests.",
        },
        "ecosystem": {
            "publisher": "DevPulse Labs",
            "apify_catalog": "https://apify.com/devpulse_labs",
            "starter_kit": "https://havsoul.gumroad.com/l/mcp-production-starter-kit",
        },
    }
