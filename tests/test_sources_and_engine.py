"""Offline unit tests for SEC EDGAR source parsers, Zero-PII scrubbing, XBRL, and RadarEngine."""

from __future__ import annotations

import unittest
from datetime import datetime, timezone
from typing import Any, Dict

from src.engine import RadarEngine
from src.models import RadarConfig, scrub_pii_text


class _StubFetcher:
    def __init__(self, routes: Dict[str, Any]) -> None:
        self._routes = routes
        self.calls = []

    def get_json(self, url: str) -> Any:
        self.calls.append(url)
        for prefix, payload in self._routes.items():
            if url.startswith(prefix):
                return payload
        raise AssertionError(f"Unexpected URL in offline test: {url}")


SAMPLE_TICKERS = {
    "0": {"cik_str": 320193, "ticker": "AAPL", "title": "Apple Inc."},
    "1": {"cik_str": 1045810, "ticker": "NVDA", "title": "NVIDIA CORP"},
}

SAMPLE_SUBMISSIONS_AAPL = {
    "cik": "0000320193",
    "name": "Apple Inc.",
    "tickers": ["AAPL"],
    "exchanges": ["Nasdaq"],
    "sic": "3571",
    "sicDescription": "Electronic Computers",
    "stateOfIncorporation": "CA",
    "addresses": {
        "business": {"street1": "ONE APPLE PARK WAY", "zipCode": "95014-0642"}
    },
    "phone": "408-996-1010",
    "filings": {
        "recent": {
            "accessionNumber": [
                "0000320193-26-000101",
                "0000320193-26-000099",
                "0001140361-26-046868",
            ],
            "filingDate": ["2026-12-07", "2026-11-03", "2026-12-03"],
            "reportDate": ["2026-12-05", "2026-09-26", "2026-12-01"],
            "form": ["8-K", "10-K", "4"],
            "items": [["1.01", "5.02", "9.01"], [], []],
            "primaryDocument": ["a8k.htm", "aapl-20260926.htm", "form4.xml"],
            "primaryDocDescription": [
                "Form 8-K Contact Mr. John Doe at ir@example.com or 408-555-1234",
                "Form 10-K Annual Report",
                "FORM 4",
            ],
            "isXBRL": [1, 1, 0],
            "isInlineXBRL": [1, 1, 0],
        }
    },
}

SAMPLE_XBRL_AAPL = {
    "cik": 320193,
    "entityName": "Apple Inc.",
    "facts": {
        "us-gaap": {
            "RevenueFromContractWithCustomerExcludingAssessedTax": {
                "label": "Revenue",
                "units": {
                    "USD": [
                        {
                            "end": "2025-09-27",
                            "val": 416000000000,
                            "fy": 2025,
                            "fp": "FY",
                            "form": "10-K",
                            "filed": "2025-11-01",
                        },
                        {
                            "end": "2026-09-26",
                            "val": 478834000000,
                            "fy": 2026,
                            "fp": "FY",
                            "form": "10-K",
                            "filed": "2026-11-03",
                        },
                    ]
                },
            },
            "NetIncomeLoss": {
                "label": "Net Income",
                "units": {
                    "USD": [
                        {
                            "end": "2025-09-27",
                            "val": 110000000000,
                            "fy": 2025,
                            "fp": "FY",
                            "form": "10-K",
                            "filed": "2025-11-01",
                        },
                        {
                            "end": "2026-09-26",
                            "val": 132175000000,
                            "fy": 2026,
                            "fp": "FY",
                            "form": "10-K",
                            "filed": "2026-11-03",
                        },
                    ]
                },
            },
            "CashAndCashEquivalentsAtCarryingValue": {
                "label": "Cash",
                "units": {
                    "USD": [
                        {
                            "end": "2026-09-26",
                            "val": 36305000000,
                            "fy": 2026,
                            "fp": "FY",
                            "form": "10-K",
                            "filed": "2026-11-03",
                        }
                    ]
                },
            },
        }
    },
}

SAMPLE_EFTS = {
    "hits": {
        "total": {"value": 2, "relation": "eq"},
        "hits": [
            {
                "_id": "0000320193-26-000101:a8k.htm",
                "_source": {
                    "ciks": ["0000320193"],
                    "display_names": ["Apple Inc. (AAPL) (CIK 0000320193)"],
                    "form": "8-K",
                    "root_forms": ["8-K"],
                    "file_date": "2026-12-07",
                    "period_ending": "2026-12-05",
                    "items": ["1.01", "5.02"],
                    "sics": ["3571"],
                    "inc_states": ["CA"],
                    "file_description": "8-K Material Definitive Agreement",
                    "adsh": "0000320193-26-000101",
                },
            },
            {
                "_id": "0001067983-26-000044:13f.xml",
                "_source": {
                    "ciks": ["0001067983"],
                    "display_names": ["BERKSHIRE HATHAWAY INC (BRK-B) (CIK 0001067983)"],
                    "form": "13F-HR",
                    "root_forms": ["13F-HR"],
                    "file_date": "2026-11-14",
                    "period_ending": "2026-09-30",
                    "items": [],
                    "sics": ["6331"],
                    "inc_states": ["DE"],
                    "file_description": "13F-HR Institutional Holdings",
                    "adsh": "0001067983-26-000044",
                },
            },
        ],
    }
}


class TestSourcesAndEngine(unittest.TestCase):
    def test_zero_pii_scrubbing(self) -> None:
        cleaned = scrub_pii_text(
            "Contact Mr. Jane Smith at compliance@corp.org or (408) 555-9988, ZIP 95014-0642."
        )
        self.assertNotIn("compliance@corp.org", cleaned)
        self.assertNotIn("555-9988", cleaned)
        self.assertNotIn("95014-0642", cleaned)
        self.assertNotIn("Mr. Jane Smith", cleaned)
        self.assertIn("[REDACTED-EMAIL]", cleaned)
        self.assertIn("[REDACTED-PHONE]", cleaned)

    def test_full_engine_pipeline_scoring_dedup_xbrl_and_brief(self) -> None:
        fetcher = _StubFetcher(
            {
                "https://www.sec.gov/files/company_tickers.json": SAMPLE_TICKERS,
                "https://data.sec.gov/submissions/CIK0000320193.json": SAMPLE_SUBMISSIONS_AAPL,
                "https://data.sec.gov/api/xbrl/companyfacts/CIK0000320193.json": SAMPLE_XBRL_AAPL,
                "https://data.sec.gov/api/xbrl/companyfacts/CIK0001067983.json": {
                    "cik": 1067983,
                    "entityName": "BERKSHIRE HATHAWAY INC",
                    "facts": {"us-gaap": {}},
                },
                "https://efts.sec.gov/LATEST/search-index": SAMPLE_EFTS,
            }
        )
        fixed_now = datetime(2026, 12, 9, 12, 0, 0, tzinfo=timezone.utc)
        engine = RadarEngine(fetcher=fetcher, clock_fn=lambda: fixed_now)
        cfg = RadarConfig.from_input(
            {
                "tickers": ["AAPL"],
                "query": "material definitive agreement",
                "forms": ["8-K", "10-K", "13F-HR", "4"],
                "lookbackDays": 90,
                "includeXbrlFacts": True,
                "maxPagesPerSource": 1,
            }
        )
        result = engine.run(cfg)

        # 3 from submissions + 2 from EFTS, with (0000320193, 0000320193-26-000101) deduplicated => 4 unique signals
        self.assertEqual(result.total_scanned, 5)
        self.assertEqual(result.total_returned, 4)

        top = result.signals[0]
        self.assertEqual(top.form, "8-K")
        self.assertEqual(top.ticker, "AAPL")
        self.assertGreaterEqual(top.materiality_score, 80.0)
        self.assertEqual(top.urgency_tier, "critical")
        self.assertIn("1.01 (Entry into a Material Definitive Agreement)", top.eight_k_items_summary)
        # Zero-PII check on free text
        self.assertNotIn("ir@example.com", top.primary_doc_description)
        self.assertNotIn("408-555-1234", top.primary_doc_description)
        self.assertNotIn("John Doe", top.primary_doc_description)

        # XBRL YoY check
        aapl_snap = [s for s in result.xbrl_snapshots if s.cik == "0000320193"][0]
        self.assertIn("revenue", aapl_snap.metrics)
        self.assertAlmostEqual(aapl_snap.metrics["revenue"].yoy_change_pct or 0.0, 15.1, places=1)
        self.assertIn("revenue", top.xbrl_highlights)

        # Markdown brief check
        self.assertIn("# SEC EDGAR Corporate Filing & XBRL Intelligence Brief", result.markdown_brief)
        self.assertIn("US-GAAP XBRL Company Fundamentals", result.markdown_brief)
        self.assertIn("478.83B", result.markdown_brief)

        # PPE billing check: 1 actor-start (0.005) + 3 queries (tickers, submissions, efts = 0.03) + 2 xbrl (0.01) + 4 signals (0.012) = 0.057
        self.assertEqual(result.billing["events"]["actor-start"], 1)
        self.assertEqual(result.billing["events"]["sec-edgar-query"], 3)
        self.assertEqual(result.billing["events"]["xbrl-companyfacts-lookup"], 2)
        self.assertEqual(result.billing["events"]["filing-signal-emitted"], 4)
        self.assertEqual(result.billing["total_usd"], 0.057)

    def test_lookup_company_xbrl_helper(self) -> None:
        fetcher = _StubFetcher(
            {
                "https://www.sec.gov/files/company_tickers.json": SAMPLE_TICKERS,
                "https://data.sec.gov/api/xbrl/companyfacts/CIK0000320193.json": SAMPLE_XBRL_AAPL,
            }
        )
        engine = RadarEngine(fetcher=fetcher)
        detail = engine.lookup_company_xbrl("AAPL")
        self.assertEqual(detail["snapshot"]["cik"], "0000320193")
        self.assertEqual(detail["snapshot"]["ticker"], "AAPL")
        self.assertIn("net_income", detail["snapshot"]["metrics"])
        self.assertEqual(detail["billing"]["total_usd"], 0.02)


if __name__ == "__main__":
    unittest.main()
