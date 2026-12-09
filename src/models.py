"""Data models, input normalization, Zero-PII scrubbers, and SEC EDGAR classification helpers."""

from __future__ import annotations

import math
import re
from dataclasses import asdict, dataclass, field
from typing import Any, Dict, Iterable, List, Mapping, Optional, Tuple

DEFAULT_USER_AGENT: str = (
    "DevPulseLabs sec-edgar-13f-8k-radar-mcp/0.1.0 support@devpulselabs.org"
)

SUPPORTED_SOURCES: Tuple[str, ...] = (
    "submissions",
    "efts",
    "xbrl_companyfacts",
)

SOURCE_LABELS: Dict[str, str] = {
    "company_tickers": "SEC EDGAR Official Company Tickers Map (www.sec.gov/files/company_tickers.json)",
    "submissions": "SEC EDGAR Submissions History API (data.sec.gov/submissions/CIK{cik}.json)",
    "xbrl_companyfacts": "SEC EDGAR XBRL CompanyFacts API (data.sec.gov/api/xbrl/companyfacts/CIK{cik}.json)",
    "efts": "SEC EDGAR Full-Text Search API (efts.sec.gov/LATEST/search-index)",
}

DEFAULT_FORMS: Tuple[str, ...] = ("8-K", "10-K", "10-Q", "13F-HR", "4")

EIGHT_K_ITEM_DESCRIPTIONS: Dict[str, str] = {
    "1.01": "Entry into a Material Definitive Agreement",
    "1.02": "Termination of a Material Definitive Agreement",
    "1.03": "Bankruptcy or Receivership",
    "1.04": "Mine Safety - Reporting of Shutdowns and Patterns of Violations",
    "1.05": "Material Cybersecurity Incidents",
    "2.01": "Completion of Acquisition or Disposition of Assets",
    "2.02": "Results of Operations and Financial Condition",
    "2.03": "Creation of a Direct Financial Obligation",
    "2.04": "Triggering Events That Accelerate or Increase a Direct Financial Obligation",
    "2.05": "Costs Associated with Exit or Disposal Activities",
    "2.06": "Material Impairments",
    "3.01": "Notice of Delisting or Failure to Satisfy a Continued Listing Rule",
    "3.02": "Unregistered Sales of Equity Securities",
    "3.03": "Material Modification to Rights of Security Holders",
    "4.01": "Changes in Registrant's Certifying Accountant",
    "4.02": "Non-Reliance on Previously Issued Financial Statements",
    "5.01": "Changes in Control of Registrant",
    "5.02": "Departure/Election of Directors or Principal Officers",
    "5.03": "Amendments to Articles of Incorporation or Bylaws",
    "5.07": "Submission of Matters to a Vote of Security Holders",
    "7.01": "Regulation FD Disclosure",
    "8.01": "Other Events",
    "9.01": "Financial Statements and Exhibits",
}

HIGH_MATERIALITY_8K_ITEMS: Tuple[str, ...] = (
    "1.01",
    "1.02",
    "1.03",
    "1.05",
    "2.01",
    "2.02",
    "2.05",
    "2.06",
    "3.01",
    "4.01",
    "4.02",
    "5.01",
    "5.02",
)

FORM_MATERIALITY_BASE: Dict[str, float] = {
    "8-K": 68.0,
    "8-K/A": 70.0,
    "10-K": 72.0,
    "10-K/A": 72.0,
    "10-Q": 58.0,
    "10-Q/A": 58.0,
    "13F-HR": 64.0,
    "13F-HR/A": 64.0,
    "SC 13D": 74.0,
    "SC 13D/A": 72.0,
    "SC 13G": 56.0,
    "4": 54.0,
    "4/A": 54.0,
    "S-1": 66.0,
    "S-1/A": 66.0,
    "DEF 14A": 52.0,
}

_EMAIL_RE = re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b")
_PHONE_RE = re.compile(r"(?:\+?1[-.\s]?)?\(?\d{3}\)?[-.\s]\d{3}[-.\s]\d{4}\b")
_HONORIFIC_NAME_RE = re.compile(
    r"\b(?:Mr\.|Mrs\.|Ms\.|Dr\.)\s+[A-Z][a-z]+(?:\s+[A-Z][a-z]+){0,2}\b"
)
_ZIP_RE = re.compile(r"\b\d{5}-\d{4}\b")
_CIK_CLEAN_RE = re.compile(r"\D+")


def sanitize_user_agent(raw: Optional[str]) -> str:
    """Return a clean SEC-compliant User-Agent string with control chars stripped."""
    if not raw or not isinstance(raw, str):
        return DEFAULT_USER_AGENT
    no_ctrl = "".join(ch if ord(ch) >= 32 else " " for ch in raw)
    cleaned = " ".join(no_ctrl.split()).strip()
    if len(cleaned) < 8 or "@" not in cleaned:
        return DEFAULT_USER_AGENT
    return cleaned


def normalize_cik(value: Any) -> Optional[str]:
    """Normalize an integer or string CIK into a 10-digit zero-padded string."""
    if value is None:
        return None
    digits = _CIK_CLEAN_RE.sub("", str(value).strip())
    if not digits:
        return None
    if len(digits) > 10:
        return None
    return digits.zfill(10)


def normalize_ticker(value: Any) -> str:
    """Normalize a public ticker symbol (uppercase, trimmed)."""
    if value is None:
        return ""
    return str(value).strip().upper()


def normalize_form_code(value: Any) -> str:
    """Normalize an SEC form code (e.g., '8k' -> '8-K', 'form 4' -> '4')."""
    text = " ".join(str(value or "").strip().upper().split())
    if not text:
        return ""
    aliases = {
        "8K": "8-K",
        "10K": "10-K",
        "10Q": "10-Q",
        "13F": "13F-HR",
        "13FHR": "13F-HR",
        "FORM 4": "4",
        "FORM4": "4",
        "S1": "S-1",
    }
    return aliases.get(text, text)


def scrub_pii_text(value: Any, max_len: int = 1200) -> str:
    """Strip emails, phone numbers, ZIP+4 codes, and honorific personal names."""
    if value is None:
        return ""
    text = " ".join(str(value).split()).strip()
    if not text:
        return ""
    text = _EMAIL_RE.sub("[REDACTED-EMAIL]", text)
    text = _PHONE_RE.sub("[REDACTED-PHONE]", text)
    text = _ZIP_RE.sub("[REDACTED-POSTAL]", text)
    text = _HONORIFIC_NAME_RE.sub("[CORPORATE-OFFICER]", text)
    if len(text) > max_len:
        return text[: max_len - 3].rstrip() + "..."
    return text


def _clean_string_list(value: Any) -> Tuple[str, ...]:
    """Normalize a list or comma-separated string into unique stripped strings."""
    if value is None:
        return ()
    items: Iterable[Any]
    if isinstance(value, str):
        items = value.split(",")
    elif isinstance(value, (list, tuple, set)):
        items = value
    else:
        return ()
    seen = set()
    cleaned: List[str] = []
    for raw in items:
        text = str(raw).strip()
        if not text:
            continue
        key = text.lower()
        if key not in seen:
            seen.add(key)
            cleaned.append(text)
    return tuple(cleaned)


def _clamp_int(value: Any, default: int, minimum: int, maximum: int) -> int:
    try:
        parsed = int(value)
    except (TypeError, ValueError):
        return default
    return max(minimum, min(maximum, parsed))


def _parse_bool(value: Any, default: bool) -> bool:
    if value is None:
        return default
    if isinstance(value, bool):
        return value
    if isinstance(value, (int, float)):
        return bool(value)
    text = str(value).strip().lower()
    if text in ("1", "true", "yes", "y", "on"):
        return True
    if text in ("0", "false", "no", "n", "off"):
        return False
    return default


def parse_optional_budget_usd(value: Any) -> Optional[float]:
    """Parse an optional USD budget cap safely, guarding non-finite values."""
    if value is None or value == "":
        return None
    try:
        numeric = float(value)
    except (TypeError, ValueError):
        return None
    if not math.isfinite(numeric) or numeric <= 0.0:
        return None
    return numeric


def parse_eight_k_items(raw_items: Any) -> Tuple[str, ...]:
    """Normalize 8-K item codes from SEC JSON (list or comma-separated string)."""
    if raw_items is None:
        return ()
    parts: Iterable[Any]
    if isinstance(raw_items, str):
        parts = re.split(r"[,;\s]+", raw_items.strip())
    elif isinstance(raw_items, (list, tuple)):
        parts = raw_items
    else:
        return ()
    seen = set()
    items: List[str] = []
    for part in parts:
        code = str(part).strip()
        if not code:
            continue
        if code not in seen:
            seen.add(code)
            items.append(code)
    return tuple(items)


def format_eight_k_items_summary(items: Iterable[str]) -> str:
    """Format 8-K item codes with official SEC descriptions."""
    rendered: List[str] = []
    for code in items:
        desc = EIGHT_K_ITEM_DESCRIPTIONS.get(code)
        if desc:
            rendered.append(f"{code} ({desc})")
        else:
            rendered.append(code)
    return "; ".join(rendered)


@dataclass
class RadarConfig:
    """Normalized configuration for Apify Actor, CLI, and MCP server execution."""

    tickers: Tuple[str, ...] = ()
    ciks: Tuple[str, ...] = ()
    query: str = ""
    keywords: Tuple[str, ...] = ()
    forms: Tuple[str, ...] = DEFAULT_FORMS
    eight_k_items: Tuple[str, ...] = ()
    sources: Tuple[str, ...] = SUPPORTED_SOURCES
    lookback_days: int = 90
    include_xbrl_facts: bool = True
    max_companies: int = 5
    max_pages_per_source: int = 2
    max_output_items: int = 30
    user_agent: str = DEFAULT_USER_AGENT
    max_budget_usd: Optional[float] = None

    @property
    def search_terms(self) -> Tuple[str, ...]:
        seen = set()
        terms: List[str] = []
        for raw in (self.query, *self.keywords):
            t = raw.strip()
            if t and t.lower() not in seen:
                seen.add(t.lower())
                terms.append(t)
        return tuple(terms)

    @classmethod
    def from_input(
        cls,
        raw: Optional[Mapping[str, Any]],
        env_max_charge_usd: Optional[str] = None,
        env_user_agent: Optional[str] = None,
    ) -> "RadarConfig":
        data = dict(raw or {})

        raw_tickers = _clean_string_list(data.get("tickers"))
        single_ticker = normalize_ticker(data.get("ticker"))
        ticker_list: List[str] = []
        seen_tickers = set()
        for t in ([single_ticker] if single_ticker else []) + [
            normalize_ticker(x) for x in raw_tickers
        ]:
            if t and t not in seen_tickers:
                seen_tickers.add(t)
                ticker_list.append(t)

        raw_ciks = _clean_string_list(data.get("ciks"))
        single_cik = normalize_cik(data.get("cik"))
        cik_list: List[str] = []
        seen_ciks = set()
        for c in ([single_cik] if single_cik else []) + [
            normalize_cik(x) for x in raw_ciks
        ]:
            if c and c not in seen_ciks:
                seen_ciks.add(c)
                cik_list.append(c)

        query = str(data.get("query") or "").strip()
        keywords = _clean_string_list(data.get("keywords"))

        raw_forms = _clean_string_list(data.get("forms"))
        forms_clean: List[str] = []
        seen_forms = set()
        for f in raw_forms:
            nf = normalize_form_code(f)
            if nf and nf not in seen_forms:
                seen_forms.add(nf)
                forms_clean.append(nf)
        forms = tuple(forms_clean) if forms_clean else DEFAULT_FORMS

        eight_k_items = parse_eight_k_items(
            data.get("eightKItems", data.get("eight_k_items"))
        )

        raw_sources = _clean_string_list(data.get("sources"))
        sources = tuple(s for s in raw_sources if s in SUPPORTED_SOURCES)
        if not sources:
            sources = SUPPORTED_SOURCES

        lookback_days = _clamp_int(
            data.get("lookbackDays", data.get("lookback_days")), 90, 0, 3650
        )
        include_xbrl_facts = _parse_bool(
            data.get("includeXbrlFacts", data.get("include_xbrl_facts")),
            True,
        )
        max_companies = _clamp_int(
            data.get("maxCompanies", data.get("max_companies")), 5, 1, 25
        )
        max_pages = _clamp_int(
            data.get("maxPagesPerSource", data.get("max_pages_per_source")), 2, 1, 5
        )
        max_output_items = _clamp_int(
            data.get("maxOutputItems", data.get("max_output_items")), 30, 1, 200
        )

        ua_raw = (
            data.get("userAgent")
            or data.get("user_agent")
            or env_user_agent
            or DEFAULT_USER_AGENT
        )
        user_agent = sanitize_user_agent(str(ua_raw))

        budget_usd = parse_optional_budget_usd(
            data.get("maxBudgetUsd", data.get("max_budget_usd"))
        )
        if budget_usd is None:
            cents = data.get("maxBudgetCents", data.get("max_budget_cents"))
            if cents is not None and cents != "":
                try:
                    cents_val = float(cents)
                    if math.isfinite(cents_val) and cents_val > 0:
                        budget_usd = cents_val / 100.0
                except (TypeError, ValueError):
                    pass
        if budget_usd is None and env_max_charge_usd is not None:
            budget_usd = parse_optional_budget_usd(env_max_charge_usd)

        return cls(
            tickers=tuple(ticker_list),
            ciks=tuple(cik_list),
            query=query,
            keywords=keywords,
            forms=forms,
            eight_k_items=eight_k_items,
            sources=sources,
            lookback_days=lookback_days,
            include_xbrl_facts=include_xbrl_facts,
            max_companies=max_companies,
            max_pages_per_source=max_pages,
            max_output_items=max_output_items,
            user_agent=user_agent,
            max_budget_usd=budget_usd,
        )


@dataclass
class XbrlMetric:
    """Single latest US-GAAP or DEI XBRL financial metric for a public filer."""

    tag: str
    label: str
    unit: str
    value: float
    end_date: str
    fiscal_year: Optional[int] = None
    fiscal_period: str = ""
    form: str = ""
    filed_date: str = ""
    prior_value: Optional[float] = None
    yoy_change_pct: Optional[float] = None

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


@dataclass
class XbrlCompanySnapshot:
    """Zero-PII corporate XBRL financial fundamentals snapshot."""

    cik: str
    entity_name: str
    ticker: str = ""
    metrics: Dict[str, XbrlMetric] = field(default_factory=dict)
    source_url: str = ""

    def to_dict(self) -> Dict[str, Any]:
        return {
            "cik": self.cik,
            "entity_name": self.entity_name,
            "ticker": self.ticker,
            "source_url": self.source_url,
            "metrics": {k: v.to_dict() for k, v in self.metrics.items()},
        }


@dataclass
class FilingSignal:
    """Normalized, Zero-PII, materiality-scored SEC EDGAR filing signal."""

    signal_id: str
    source: str
    cik: str
    ticker: str
    company_name: str
    form: str
    accession_number: str
    filing_date: str
    report_date: str = ""
    primary_document: str = ""
    primary_doc_description: str = ""
    eight_k_items: List[str] = field(default_factory=list)
    eight_k_items_summary: str = ""
    sic_code: str = ""
    sic_description: str = ""
    exchange: str = ""
    state_of_inc: str = ""
    is_xbrl: bool = False
    is_inline_xbrl: bool = False
    materiality_score: float = 0.0
    relevance_match_score: float = 0.0
    priority_score: float = 0.0
    urgency_tier: str = "low"
    matched_keywords: List[str] = field(default_factory=list)
    xbrl_highlights: Dict[str, Any] = field(default_factory=dict)
    official_url: str = ""
    index_url: str = ""
    zero_pii_verified: bool = True

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


@dataclass
class RadarRunResult:
    """Structured output returned across Apify Dataset/KV, CLI, and MCP tools."""

    run_timestamp: str
    query_summary: Dict[str, Any]
    total_scanned: int
    total_returned: int
    signals: List[FilingSignal]
    xbrl_snapshots: List[XbrlCompanySnapshot]
    billing: Dict[str, Any]
    markdown_brief: str
    warnings: List[str] = field(default_factory=list)

    def to_summary_dict(self) -> Dict[str, Any]:
        return {
            "run_timestamp": self.run_timestamp,
            "query_summary": self.query_summary,
            "total_scanned": self.total_scanned,
            "total_returned": self.total_returned,
            "billing": self.billing,
            "warnings": self.warnings,
            "xbrl_snapshots": [snap.to_dict() for snap in self.xbrl_snapshots],
            "signals": [item.to_dict() for item in self.signals],
        }
