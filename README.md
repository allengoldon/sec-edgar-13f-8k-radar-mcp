# SEC EDGAR 8-K, 10-K, 13F, Form 4 & XBRL Radar MCP

**Monitor official US SEC EDGAR filings (`8-K`, `10-K`, `10-Q`, `13F-HR`, `Form 4`) and US-GAAP XBRL fundamentals with YoY deltas, 8-K item decoding, and `0–100` materiality scoring — zero scraping, zero API keys.**

| ☁️ Try Hosted Cloud MCP (24×7) | ⚡ Run Zero-Install via `uvx` | 📄 White-Label RegTech PDF & Kit |
| --- | --- | --- |
| [**Launch on Apify Cloud MCP →**](https://mcp.apify.com/?actors=devpulse_labs/sec-edgar-13f-8k-radar-mcp)<br>[Apify Store (`devpulse_labs`)](https://apify.com/devpulse_labs/sec-edgar-13f-8k-radar-mcp) | [**Copy `.vscode/mcp.json` & `uvx` →**](#quick-start-zero-install-uvx--ide-mcp-setup)<br>[GitHub Source](https://github.com/allengoldon/sec-edgar-13f-8k-radar-mcp) | [**Preview White-Label RegTech PDF (`Cmd/Ctrl+P`) →**](https://allengoldon.github.io/previews/us-regulatory-sec-federal-register-dossier.html)<br>[**Buy US Regulatory Kit ($49/$99)**](https://havsoul.gumroad.com/l/us-regulatory-sec-federal-register-pack) · [**All-Access ($99/$149)**](https://havsoul.gumroad.com/l/devpulse-all-access-bundle) |

> **Free Browser Sandboxes, Playbook & CI Gate:** [**Free MCP Client Sandbox Tester**](https://allengoldon.github.io/mcp-client-sandbox-tester/) · [**Zero-Upload CSV & Invoice Auditor Sandbox**](https://allengoldon.github.io/demos/local-csv-invoice-auditor-sandbox.html) · [**MCP Server SSRF & DNS-Pinning Production Guide**](https://allengoldon.github.io/guides/mcp-server-ssrf-dns-pinning-production-guide.html) · [**DevPulse AI-Ready PR Gate (GitHub Marketplace)**](https://github.com/marketplace/actions/devpulse-ai-ready-pr-gate)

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

## Quick Start: Zero-Install `uvx` & IDE MCP Setup

No third-party dependencies required for CLI or MCP server mode (Python 3.9+ standard library only).

### 1. Run Immediately via `uvx` (Zero Clone)

```bash
# Monitor Apple & NVIDIA 8-K, 10-K, 13F-HR & Form 4 filings with XBRL via uvx
uvx --from git+https://github.com/allengoldon/sec-edgar-13f-8k-radar-mcp \
  sec-edgar-13f-8k-radar-mcp \
  --tickers "AAPL,NVDA" \
  --forms "8-K,10-K,10-Q,13F-HR,4" \
  --format markdown

# Local CLI run exporting EFTS 8-K material agreements + SEC_FILING_BRIEF.md
python3 -B -m src.main \
  --query "material definitive agreement" \
  --forms "8-K" \
  --eight-k-items "1.01,2.02,5.02" \
  --lookback-days 30 \
  --format markdown \
  --output-json ./out/sec_signals.json \
  --output-md ./out/SEC_FILING_BRIEF.md
```

### 2. VS Code (`.vscode/mcp.json`)

```json
{
  "servers": {
    "sec-edgar-13f-8k-radar": {
      "type": "stdio",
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

### 3. Claude Desktop / Cursor / Windsurf (`mcp.json`)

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

### 4. Hosted Streamable JSON-RPC 2.0 HTTP Mode (`/mcp` & `/health`)

- **One-Click Cloud MCP:** [`https://mcp.apify.com/?actors=devpulse_labs/sec-edgar-13f-8k-radar-mcp`](https://mcp.apify.com/?actors=devpulse_labs/sec-edgar-13f-8k-radar-mcp)
- **Local HTTP Server:** `python3 -B -m src.main --mcp-http --http-host 127.0.0.1 --http-port 8080`

---

## Free CLI/MCP vs. Commercial White-Label Kit ($49–$99 / $99–$149 Bundle)

| Capability | Free Open-Source CLI & MCP (MIT) | [US Regulatory Intelligence Kit ($49 Solo / $99 Team)](https://havsoul.gumroad.com/l/us-regulatory-sec-federal-register-pack) | [DevPulse All-Access Bundle ($99 Solo / $149 Team)](https://havsoul.gumroad.com/l/devpulse-all-access-bundle) |
| --- | :---: | :---: | :---: |
| Live SEC EDGAR 8-K/10-K/13F/Form 4 & XBRL CompanyFacts JSON + MD | ✅ | ✅ | ✅ |
| `uvx` Stdio MCP + Hosted HTTP `/mcp` Server | ✅ | ✅ | ✅ |
| **White-label print/PDF US Regulatory Compliance Dossier** ([Live Preview](https://allengoldon.github.io/previews/us-regulatory-sec-federal-register-dossier.html)) | — | ✅ | ✅ |
| **Unified SEC EDGAR + Federal Register Rulemaking + OFAC KYB Alert Pipelines** | — | ✅ | ✅ |
| **Compliance Monitoring Playbooks + Apify MCP Bridge Scripts** | — | ✅ | ✅ |
| **All 10+ RegTech, DevSecOps, AI FinOps, GEO/SEO & MCP Starter Kits (Save 60%+)** | — | — | ✅ |
| **Pricing Model** | Free (MIT) / Pay-Per-Event on Apify | **One-time purchase (Zero SaaS lock-in)** | **One-time purchase (All future v1.x updates)** |

---

## Key Capabilities

- **100% Official US SEC EDGAR JSON APIs (Zero Scraping, Zero API Keys Required):**
  - **Company Ticker Directory:** `https://www.sec.gov/files/company_tickers.json` (ticker-to-CIK10 resolution).
  - **Submissions History:** `https://data.sec.gov/submissions/CIK{cik}.json` (`8-K`, `10-K`, `10-Q`, `13F-HR`, `4`, `S-1`, `DEF 14A`, `SC 13D`, plus parsed 8-K item codes).
  - **XBRL CompanyFacts:** `https://data.sec.gov/api/xbrl/companyfacts/CIK{cik}.json` (US-GAAP/DEI Revenue, Operating Income, Net Income, Assets, Cash, Equity, Diluted EPS, and YoY % deltas).
  - **Full-Text EFTS Search:** `https://efts.sec.gov/LATEST/search-index` (keyword search across filings, exhibits, forms, and date windows).
- **0–100 Materiality & Relevance Scoring:** Ranks filings by form materiality, critical 8-K event codes (`1.03`, `1.05`, `4.02`, `5.01`, `1.01`, `2.02`, `5.02`), recency, Inline XBRL presence, and query relevance (`critical >= 80`, `high >= 60`, `medium >= 40`).
- **DNS-Pinned SSRF Allowlist, SEC Fair Access & Zero-PII:** Strictly restricts HTTPS port `443` to `www.sec.gov`, `data.sec.gov`, and `efts.sec.gov`, sends descriptive SEC-compliant `User-Agent`, enforces `<= 8 req/s` spacing with `Retry-After` backoff, caps bounded decompression at `32 MiB`, and strips registrant addresses/phones/personal contacts.

---

## Pay-Per-Event (PPE) Pricing & Input Parameters

| Event Name | Description | Unit Price (USD) |
| --- | --- | ---: |
| `actor-start` | Charged once when an SEC EDGAR Radar run initializes | `$0.005` |
| `sec-edgar-query` | Charged per official `sec.gov` / `data.sec.gov` / `efts.sec.gov` JSON request | `$0.010` |
| `xbrl-companyfacts-lookup` | Charged per company XBRL US-GAAP fundamentals lookup | `$0.005` |
| `filing-signal-emitted` | Charged per deduplicated, scored, Zero-PII filing signal emitted | `$0.003` |

Example run (`company_tickers` + 2 `submissions` + 2 `xbrl_companyfacts` + 15 signals): `$0.005 + 3 × $0.010 + 2 × $0.005 + 15 × $0.003 = $0.090`.

| Field | Type | Default | Description |
| --- | --- | --- | --- |
| `tickers` / `ciks` | stringList | `[]` | US public tickers or direct SEC CIK identifiers. |
| `query` / `keywords` | string / stringList | `""` / `[]` | Full-text EFTS search query and relevance scoring keywords. |
| `forms` / `eightKItems` | stringList | `["8-K","10-K","10-Q","13F-HR","4"]` / `[]` | SEC form types and optional 8-K item codes (`1.01`, `1.05`, `5.02`). |
| `lookbackDays` / `includeXbrlFacts` | integer / boolean | `90` / `true` | Filing window in days and US-GAAP XBRL enrichment toggle. |
| `maxCompanies` / `maxOutputItems` | integer | `5` / `30` | Max companies queried (`1–25`) and ranked signals emitted (`1–200`). |
| `userAgent` / `maxBudgetCents` | string / integer | _(default)_ / `0` | Custom SEC Fair Access `User-Agent` and optional soft budget cap. |

### Exposed MCP Tools & Resources

- **Tools:** `search_sec_edgar_filings`, `lookup_company_xbrl_facts`, `get_sec_filing_brief`, `list_sec_edgar_sources`
- **Resources:** `sec-edgar-radar://sources`, `sec-edgar-radar://pricing`
- **Output Artifacts:** Apify Dataset (`items`), Key-Value Store `OUTPUT`, Key-Value Store `SEC_FILING_BRIEF.md`.

---

## Testing

```bash
python3 -B -m unittest discover -s tests -p "test_*.py" -v
```

---

## Upgrade to Executive RegTech Briefs, CI/CD PR Gates & 24×7 Hosted MCP

- **Vertical Toolkit:** [**US Regulatory Intelligence Kit ($49 Solo / $99 Team)**](https://havsoul.gumroad.com/l/us-regulatory-sec-federal-register-pack) — Printable white-label RegTech HTML/PDF dossier ([**Live Preview**](https://allengoldon.github.io/previews/us-regulatory-sec-federal-register-dossier.html) — press `Cmd/Ctrl+P` to test PDF export), SEC EDGAR + Federal Register pipelines, and Apify MCP bridge scripts.
- **Full 10-in-1 Engineering, RegTech, FinOps, GEO & DevSecOps Suite (Save 60%+):** Unlock [**DevPulse All-Access Bundle ($99 Solo / $149 Team)**](https://havsoul.gumroad.com/l/devpulse-all-access-bundle).
- **Automated GitHub CI/CD PR Blocking Gate:** Install [**DevPulse AI-Ready PR Gate (GitHub Marketplace)**](https://github.com/marketplace/actions/devpulse-ai-ready-pr-gate) ([Source](https://github.com/allengoldon/devpulse-ai-ready-pr-gate)).
- **24×7 Hosted Cloud MCP & Apify Store:** Run zero-config scheduled jobs on [Apify Store (`devpulse_labs/sec-edgar-13f-8k-radar-mcp`)](https://apify.com/devpulse_labs/sec-edgar-13f-8k-radar-mcp) or wire Claude Desktop, Cursor, and Windsurf directly to [`https://mcp.apify.com/?actors=devpulse_labs/sec-edgar-13f-8k-radar-mcp`](https://mcp.apify.com/?actors=devpulse_labs/sec-edgar-13f-8k-radar-mcp) · [GitHub Source](https://github.com/allengoldon/sec-edgar-13f-8k-radar-mcp).
