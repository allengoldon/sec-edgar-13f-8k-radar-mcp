# SEC EDGAR 8-K, 10-K, 13F, Form 4 & XBRL Radar MCP

Monitor live US **SEC EDGAR** public corporate filings and **US-GAAP XBRL** financial fundamentals directly via official SEC JSON APIs (`www.sec.gov/files/company_tickers.json`, `data.sec.gov/submissions/CIK{cik}.json`, `data.sec.gov/api/xbrl/companyfacts/CIK{cik}.json`, and `efts.sec.gov/LATEST/search-index`) from a single Apify Actor, `uvx`-installable CLI, or Hosted/Stdio **Model Context Protocol (MCP)** server.

Built for financial analysts, corporate compliance teams, legal/IR researchers, institutional 13F observers, and AI research agents requiring structured `8-K` material event parsing, `10-K`/`10-Q`/`13F-HR`/`Form 4` monitoring, US-GAAP XBRL fundamentals with YoY deltas, `0–100` materiality scoring, and Zero-PII `SEC_FILING_BRIEF.md` executive briefs without HTML scraping or paid API keys.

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

## DevPulse Labs Ecosystem & Production Starter Kit

- **Hosted Apify Actors & Intelligence Radars:** Explore the full **DevPulse Labs** catalog on Apify Store at [https://apify.com/devpulse_labs](https://apify.com/devpulse_labs).
- **Build & Monetize Hardened MCP Servers Faster:** Grab the [**MCP Production Starter Kit ($29/$49)**](https://havsoul.gumroad.com/l/mcp-production-starter-kit) — production-ready Python & TypeScript MCP server templates (`stdio` + Streamable HTTP) with DNS-pinned SSRF defense, Zero-PII scrubbing, rate-limit backoff, and micro-USD PPE budget circuit breakers.

---

## Testing

```bash
python3 -B -m unittest discover -s tests -p "test_*.py" -v
```

---

## Hosted Cloud MCP & Companion DevPulse Labs Tools

- **Run Hosted on Apify Store:** [Apify Actor (`devpulse_labs/sec-edgar-13f-8k-radar-mcp`)](https://apify.com/devpulse_labs/sec-edgar-13f-8k-radar-mcp) — Pay-Per-Event pricing with a free tier.
- **One-Click Hosted MCP Endpoint:** [`https://mcp.apify.com/?actors=devpulse_labs/sec-edgar-13f-8k-radar-mcp`](https://mcp.apify.com/?actors=devpulse_labs/sec-edgar-13f-8k-radar-mcp) *(connect Claude Desktop, Cursor, or Windsurf using your Apify API token via `@apify/actors-mcp-server`).*
- **Build Your Own Hardened MCP Servers:** [**MCP Server & AI Agent Guardrail Production Starter Kit (`$29` Starter / `$49` Pro)**](https://havsoul.gumroad.com/l/mcp-production-starter-kit) — 5 Python stdlib & TypeScript ESM `stdio` + Streamable HTTP templates with SSRF DNS-pinning, token-bucket rate limiting, prompt-injection quarantine, and micro-USD budget circuit breakers.
- **Clip Web Tables & Technical Docs Offline:** [**Web Table & Docs Clipper Pro (`$19` Personal / `$49` Team)**](https://havsoul.gumroad.com/l/web-table-docs-clipper-pro) — 100% client-side Chrome extension (`connect-src 'none'`) exporting HTML tables (`colspan`/`rowspan`) & docs to GFM Markdown, deduplicated JSON, and Excel-safe UTF-8 CSV.
- **Audit Websites for AI Search (GEO/SEO):** [**AI Search GEO/SEO Agency Delivery Kit (`$29` Solo / `$59` Agency)**](https://havsoul.gumroad.com/l/ai-geo-audit-agency-kit) + free browser [**DevPulse GEO Tools (`llms.txt`, 14 AI Bots `robots.txt` & JSON-LD)**](https://allengoldon.github.io/llms-txt-geo-tools/).
- **Save 60%+ With the Flagship Bundle:** [**DevPulse All-Access Bundle (`$99` Solo / `$149` Agency Unlimited)**](https://havsoul.gumroad.com/l/devpulse-all-access-bundle) **(`LIVE!`)** — flagship B2B engineering kits + Unified Audit Runner + All-18 Live Apify MCP Enterprise Bridge.
- **Full Ecosystem Hub:** Explore all 24 MCP servers (18 live on Apify), 13 live Gumroad packs, 16 zero-upload browser suites, 2 live Chrome Web Store extensions, and 1 GitHub Action at [github.com/allengoldon](https://github.com/allengoldon).
