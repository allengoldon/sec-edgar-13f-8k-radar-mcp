# SEC EDGAR 8-K, 10-K, 13F, Form 4 & XBRL Radar MCP

Monitor live US **SEC EDGAR** public corporate filings and **US-GAAP XBRL** financial fundamentals directly via official SEC JSON APIs (`www.sec.gov/files/company_tickers.json`, `data.sec.gov/submissions/CIK{cik}.json`, `data.sec.gov/api/xbrl/companyfacts/CIK{cik}.json`, and `efts.sec.gov/LATEST/search-index`) from a single Apify Actor, `uvx`-installable CLI, or Hosted/Stdio **Model Context Protocol (MCP)** server.

> **Run 24×7 Hosted or Upgrade Your Workflow:**
> - **Run Hosted on Apify Store / Cloud MCP:** [Apify Store (`devpulse_labs/sec-edgar-13f-8k-radar-mcp`)](https://apify.com/devpulse_labs/sec-edgar-13f-8k-radar-mcp) · [One-Click Hosted MCP (`mcp.apify.com`)](https://mcp.apify.com/?actors=devpulse_labs/sec-edgar-13f-8k-radar-mcp) · [GitHub Source](https://github.com/allengoldon/sec-edgar-13f-8k-radar-mcp)
> - **Need Ready-to-Use US SEC EDGAR, 13F/8-K & Federal Register Workflows?** → [**US Regulatory, SEC EDGAR & Federal Register Intelligence Pack**](https://havsoul.gumroad.com/l/us-regulatory-sec-federal-register-pack) · [**Live White-Label RegTech Brief Preview (`Cmd/Ctrl+P` → PDF)**](https://allengoldon.github.io/previews/us-regulatory-sec-federal-register-dossier.html)
> - **Get All 10+ Engineering, GEO, DevSecOps & MCP Kits (Save 60%+):** → [**DevPulse All-Access Bundle ($99 Solo / $149 Team)**](https://havsoul.gumroad.com/l/devpulse-all-access-bundle)
> - **Enforce Automated GitHub CI/CD PR Blocking Gates:** → [**DevPulse AI-Ready PR Gate (GitHub Marketplace)**](https://github.com/marketplace/actions/devpulse-ai-ready-pr-gate)

Built for financial analysts, corporate compliance teams, legal/IR researchers, institutional 13F observers, and AI research agents requiring structured `8-K` material event parsing, `10-K`/`10-Q`/`13F-HR`/`Form 4` monitoring, US-GAAP XBRL fundamentals with YoY deltas, `0–100` materiality scoring, and Zero-PII `SEC_FILING_BRIEF.md` executive briefs without HTML scraping or paid API keys.

---

## Live Sample Output (Real Engine JSON + `SEC_FILING_BRIEF.md`)

Running `sec-edgar-13f-8k-radar-mcp` extracts materiality-scored 8-K/10-K/13F/Form 4 filings alongside US-GAAP XBRL fundamentals with YoY deltas:

```json
{
  "signal_id": "sec:0001045810-26-000215",
  "source": "submissions",
  "cik": "0001045810",
  "ticker": "NVDA",
  "company_name": "NVIDIA CORP",
  "form": "8-K",
  "filing_date": "2026-11-20",
  "eight_k_items": ["2.02", "9.01"],
  "eight_k_items_summary": "Item 2.02 Results of Operations; Item 9.01 Financial Statements",
  "is_inline_xbrl": true,
  "materiality_score": 86.0,
  "priority_score": 88.5,
  "urgency_tier": "critical",
  "official_url": "https://www.sec.gov/Archives/edgar/data/1045810/000104581026000215/nvda-20261120.htm"
}
```

Sample `SEC_FILING_BRIEF.md` Prioritized Filings:

| Tier | Score | Form | Ticker | Company | Filing Date | 8-K Items / Context | Official Filing |
| --- | ---: | --- | --- | --- | --- | --- | --- |
| `CRITICAL` | `88.5` | `8-K` | `NVDA` | NVIDIA CORP | `2026-11-20` | Item 2.02 Results of Operations; Item 9.01 Financial Statements | [SEC Filing](https://www.sec.gov/Archives/edgar/data/1045810/000104581026000215/nvda-20261120.htm) |

---

## Key Capabilities

- **100% Official US SEC EDGAR JSON APIs (Zero Scraping, Zero API Keys Required):**
  - **Company Ticker Directory:** `https://www.sec.gov/files/company_tickers.json` (ticker-to-CIK10 resolution).
  - **Submissions History:** `https://data.sec.gov/submissions/CIK{cik}.json` (`8-K`, `10-K`, `10-Q`, `13F-HR`, `4`, `S-1`, `DEF 14A`, `SC 13D`, plus parsed 8-K item codes `1.01`, `1.05`, `2.02`, `4.02`, `5.02`, etc.).
  - **XBRL CompanyFacts:** `https://data.sec.gov/api/xbrl/companyfacts/CIK{cik}.json` (canonical US-GAAP / DEI metrics: Revenue, Operating Income, Net Income, Assets, Liabilities, Cash & Equivalents, Equity, Diluted EPS, Shares Outstanding, and YoY % changes).
  - **Full-Text EFTS Search:** `https://efts.sec.gov/LATEST/search-index` (keyword search across filings, exhibits, forms, and custom date windows).
- **0–100 Materiality & Relevance Scoring:** Ranks filings by form materiality, critical 8-K event codes (`1.03`, `1.05`, `4.02`, `5.01`, `1.01`, `2.02`, `5.02`), recency, Inline XBRL presence, and query relevance (`critical >= 80`, `high >= 60`, `medium >= 40`, `low < 40`).
- **Executive Markdown Brief (`SEC_FILING_BRIEF.md`):** Summarizes US-GAAP XBRL company fundamentals alongside prioritized SEC filings and official `sec.gov/Archives/edgar/data/...` document links.
- **Zero-PII Compliance by Design:** Corporate public filings only; drops registrant `addresses`, `phone`, and individual flags, and scrubs emails, phone numbers, postal codes, and honorific personal names from free text.
- **DNS-Pinned SSRF Allowlist & SEC Fair Access Rate Limiting:** Restricts HTTPS port `443` strictly to allowlisted `sec.gov` subdomains (`www.sec.gov`, `data.sec.gov`, `efts.sec.gov`), pins validated public IPs across TCP connect, validates redirect hops, sends a descriptive SEC-compliant `User-Agent` header, enforces `<= 8 req/s` spacing with `Retry-After` backoff, and caps bounded gzip/deflate decompression (`32 MiB`).
- **Exact Micro-USD PPE Ledger:** Supports Apify Pay-Per-Event (PPE) billing with `math.isfinite()` protection for Unlimited budgets and graceful soft-stopping under finite caps.

---

## Quick Start (`uvx` Zero-Install MCP & CLI)

Run directly as a stdio MCP server with **`uvx`** (no manual cloning required):

```bash
uvx --from git+https://github.com/allengoldon/sec-edgar-13f-8k-radar-mcp sec-edgar-13f-8k-radar-mcp --mcp
```

Or run locally from source (Python 3.9+ standard library only, zero external runtime dependencies):

```bash
python3 -B -m src.main --mcp
```

Or start the Hosted Streamable JSON-RPC 2.0 HTTP MCP server (also auto-enabled on Apify Standby):

```bash
python3 -B -m src.main --mcp-http --http-host 127.0.0.1 --http-port 8080
```

### Claude Desktop / Cursor / Windsurf MCP Config (`uvx`)

```json
{
  "mcpServers": {
    "sec-edgar-13f-8k-radar": {
      "command": "uvx",
      "args": [
        "--from",
        "git+https://github.com/allengoldon/sec-edgar-13f-8k-radar-mcp",
        "sec-edgar-13f-8k-radar-mcp",
        "--mcp"
      ]
    }
  }
}
```

### Exposed MCP Tools & Resources

- **`search_sec_edgar_filings`**: Queries SEC `company_tickers`, `submissions`, `EFTS`, and `companyfacts` by ticker, CIK, full-text query, form codes (`8-K`, `10-K`, `10-Q`, `13F-HR`, `4`), 8-K item codes, and lookback window.
- **`lookup_company_xbrl_facts`**: Fetches latest Zero-PII US-GAAP / DEI XBRL fundamentals and YoY % deltas for any ticker or CIK.
- **`get_sec_filing_brief`**: Generates `SEC_FILING_BRIEF.md` executive Markdown brief.
- **`list_sec_edgar_sources`**: Lists official `sec.gov` JSON endpoints, 8-K item reference codes, Zero-PII/SSRF controls, and DevPulse Labs ecosystem links.
- **Resources:** `sec-edgar-radar://sources` and `sec-edgar-radar://pricing`.

---

## Standalone CLI Usage

```bash
# Monitor Apple & NVIDIA 8-K, 10-K, 10-Q, 13F-HR, and Form 4 filings with XBRL fundamentals
python3 -B -m src.main --tickers AAPL,NVDA --forms 8-K,10-K,10-Q,13F-HR,4 --lookback-days 90 --max-output-items 20

# Run full-text EFTS search for Form 8-K Item 1.01 material agreements and export Markdown brief
python3 -B -m src.main \
  --query "material definitive agreement" \
  --forms 8-K \
  --eight-k-items 1.01,2.02,5.02 \
  --lookback-days 30 \
  --format markdown \
  --output-json ./out/sec_signals.json \
  --output-md ./out/SEC_FILING_BRIEF.md
```

---

## Pay-Per-Event (PPE) Pricing

| Event Name | Description | Unit Price (USD) |
| --- | --- | ---: |
| `actor-start` | Charged once when an SEC EDGAR Radar run initializes | `$0.005` |
| `sec-edgar-query` | Charged per official `sec.gov` / `data.sec.gov` / `efts.sec.gov` JSON request | `$0.010` |
| `xbrl-companyfacts-lookup` | Charged per company XBRL US-GAAP fundamentals lookup | `$0.005` |
| `filing-signal-emitted` | Charged per deduplicated, scored, Zero-PII filing signal emitted | `$0.003` |

Example run (`company_tickers` + 2 company `submissions` + 2 `xbrl_companyfacts` + 15 signals emitted):
`$0.005 + 3 × $0.010 + 2 × $0.005 + 15 × $0.003 = $0.090`.

---

## Input Parameters

| Field | Type | Default | Description |
| --- | --- | --- | --- |
| `tickers` | stringList | `[]` | US public tickers resolved via `company_tickers.json` (e.g., `["AAPL", "NVDA"]`). |
| `ciks` | stringList | `[]` | Direct SEC CIK identifiers (e.g., `["0000320193"]`). |
| `query` | string | `""` | Full-text EFTS query across `efts.sec.gov/LATEST/search-index`. |
| `keywords` | stringList | `[]` | Additional relevance scoring keywords. |
| `forms` | stringList | `["8-K", "10-K", "10-Q", "13F-HR", "4"]` | SEC form types to monitor. |
| `eightKItems` | stringList | `[]` | Optional 8-K item codes filter (e.g., `["1.01", "1.05", "5.02"]`). |
| `sources` | stringList | `["submissions", "efts", "xbrl_companyfacts"]` | Official SEC EDGAR endpoints to query. |
| `lookbackDays` | integer | `90` | Recent filing window in days (`0` disables date filtering). |
| `includeXbrlFacts` | boolean | `true` | Attach US-GAAP XBRL company fundamentals. |
| `maxCompanies` | integer | `5` | Max companies queried for submissions & XBRL (`1–25`). |
| `maxPagesPerSource` | integer | `2` | Max EFTS search pages (`1–5`). |
| `maxOutputItems` | integer | `30` | Maximum ranked corporate filing signals emitted (`1–200`). |
| `userAgent` | string | _(DevPulse Labs default)_ | Custom descriptive SEC Fair Access `User-Agent` header. |
| `maxBudgetCents` | integer | `0` | Optional soft budget cap in USD cents (`0` inherits platform limits). |

---

## Testing

```bash
python3 -B -m unittest discover -s tests -p "test_*.py" -v
```

---

## Upgrade to Production Automation, White-Label Packs & 24×7 Hosted MCP

- **Vertical Toolkit:** [**US Regulatory, SEC EDGAR & Federal Register Intelligence Pack**](https://havsoul.gumroad.com/l/us-regulatory-sec-federal-register-pack) — Production compliance pipelines pairing SEC EDGAR 8-K/10-K/13F/XBRL monitoring with US Federal Register rulemaking alerts and Apify MCP bridge scripts.
- **Full 10-in-1 Engineering, FinOps, GEO & DevSecOps Suite (Save 60%+):** Unlock the [**DevPulse All-Access Bundle ($99 Solo / $149 Team)**](https://havsoul.gumroad.com/l/devpulse-all-access-bundle).
- **Automated GitHub CI/CD PR Blocking Gate:** Enforce OpenAPI diffs, security headers, `llms.txt`, and SSRF checks on every PR with [**DevPulse AI-Ready PR Gate (GitHub Marketplace)**](https://github.com/marketplace/actions/devpulse-ai-ready-pr-gate).
- **24×7 Hosted Cloud MCP & Apify Store:** Run zero-config scheduled jobs on [Apify Store (`devpulse_labs/sec-edgar-13f-8k-radar-mcp`)](https://apify.com/devpulse_labs/sec-edgar-13f-8k-radar-mcp) or wire Claude Desktop, Cursor, and Windsurf directly to [`https://mcp.apify.com/?actors=devpulse_labs/sec-edgar-13f-8k-radar-mcp`](https://mcp.apify.com/?actors=devpulse_labs/sec-edgar-13f-8k-radar-mcp) · [GitHub Source](https://github.com/allengoldon/sec-edgar-13f-8k-radar-mcp).
