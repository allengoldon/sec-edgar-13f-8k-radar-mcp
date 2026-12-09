"""Unit tests for MCP stdio/HTTP servers, CLI outputs, and Apify/Glama/Pyproject schemas."""

from __future__ import annotations

import io
import json
import tempfile
import threading
import unittest
import urllib.request
from pathlib import Path
from typing import Any, Dict

from src.engine import RadarEngine
from src.main import run_cli
from src.mcp_server import SecEdgarRadarMcpServer, make_mcp_http_server
from tests.test_sources_and_engine import (
    SAMPLE_EFTS,
    SAMPLE_SUBMISSIONS_AAPL,
    SAMPLE_TICKERS,
    SAMPLE_XBRL_AAPL,
    _StubFetcher,
)

ROOT_DIR = Path(__file__).resolve().parent.parent


def _make_stub_engine() -> RadarEngine:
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
    return RadarEngine(fetcher=fetcher)


class TestMcpCliAndSchemas(unittest.TestCase):
    def test_mcp_stdio_lifecycle_tools_and_resources(self) -> None:
        server = SecEdgarRadarMcpServer(engine=_make_stub_engine())
        requests = [
            {"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {}},
            {"jsonrpc": "2.0", "method": "notifications/initialized"},
            {"jsonrpc": "2.0", "id": 2, "method": "ping"},
            {"jsonrpc": "2.0", "id": 3, "method": "tools/list"},
            {
                "jsonrpc": "2.0",
                "id": 4,
                "method": "tools/call",
                "params": {"name": "list_sec_edgar_sources", "arguments": {}},
            },
            {
                "jsonrpc": "2.0",
                "id": 5,
                "method": "tools/call",
                "params": {
                    "name": "lookup_company_xbrl_facts",
                    "arguments": {"ticker_or_cik": "AAPL"},
                },
            },
            {
                "jsonrpc": "2.0",
                "id": 6,
                "method": "tools/call",
                "params": {
                    "name": "search_sec_edgar_filings",
                    "arguments": {"tickers": ["AAPL"], "lookback_days": 0},
                },
            },
            {
                "jsonrpc": "2.0",
                "id": 7,
                "method": "tools/call",
                "params": {
                    "name": "get_sec_filing_brief",
                    "arguments": {"tickers": ["AAPL"], "lookback_days": 0},
                },
            },
            {"jsonrpc": "2.0", "id": 8, "method": "resources/list"},
            {
                "jsonrpc": "2.0",
                "id": 9,
                "method": "resources/read",
                "params": {"uri": "sec-edgar-radar://pricing"},
            },
        ]

        stdin = io.StringIO("\n".join(json.dumps(r) for r in requests) + "\n")
        stdout = io.StringIO()
        server.serve_stdio(stdin=stdin, stdout=stdout)

        responses = [
            json.loads(line)
            for line in stdout.getvalue().splitlines()
            if line.strip()
        ]
        # notifications/initialized produces no response -> 9 responses
        self.assertEqual(len(responses), 9)
        by_id: Dict[Any, Dict[str, Any]] = {r["id"]: r for r in responses}
        self.assertEqual(
            by_id[1]["result"]["serverInfo"]["name"],
            "sec-edgar-13f-8k-radar-mcp",
        )
        tool_names = [t["name"] for t in by_id[3]["result"]["tools"]]
        self.assertEqual(
            tool_names,
            [
                "search_sec_edgar_filings",
                "lookup_company_xbrl_facts",
                "get_sec_filing_brief",
                "list_sec_edgar_sources",
            ],
        )
        self.assertFalse(by_id[4]["result"]["isError"])
        self.assertFalse(by_id[5]["result"]["isError"])
        self.assertEqual(
            by_id[5]["result"]["structuredContent"]["snapshot"]["ticker"],
            "AAPL",
        )
        self.assertGreaterEqual(
            by_id[6]["result"]["structuredContent"]["total_returned"], 1
        )
        self.assertIn(
            "SEC EDGAR Corporate Filing & XBRL Intelligence Brief",
            by_id[7]["result"]["content"][0]["text"],
        )
        pricing_json = json.loads(by_id[9]["result"]["contents"][0]["text"])
        self.assertEqual(len(pricing_json["events"]), 4)

    def test_mcp_http_endpoint_and_health(self) -> None:
        httpd = make_mcp_http_server(host="127.0.0.1", port=0, engine=_make_stub_engine())
        port = httpd.server_address[1]
        thread = threading.Thread(target=httpd.serve_forever, daemon=True)
        thread.start()
        try:
            with urllib.request.urlopen(f"http://127.0.0.1:{port}/health", timeout=5) as resp:
                health = json.loads(resp.read().decode("utf-8"))
                self.assertEqual(health["status"], "ok")

            req = urllib.request.Request(
                f"http://127.0.0.1:{port}/mcp",
                data=json.dumps({"jsonrpc": "2.0", "id": 11, "method": "ping"}).encode("utf-8"),
                headers={"Content-Type": "application/json"},
                method="POST",
            )
            with urllib.request.urlopen(req, timeout=5) as resp:
                body = json.loads(resp.read().decode("utf-8"))
                self.assertEqual(body["id"], 11)
                self.assertEqual(body["result"], {})
        finally:
            httpd.shutdown()
            httpd.server_close()

    def test_cli_json_and_markdown_outputs(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            out_json = Path(tmp) / "out.json"
            out_md = Path(tmp) / "SEC_FILING_BRIEF.md"
            buf = io.StringIO()
            old_stdout = __import__("sys").stdout
            try:
                __import__("sys").stdout = buf
                rc = run_cli(
                    [
                        "--tickers",
                        "AAPL",
                        "--lookback-days",
                        "0",
                        "--output-json",
                        str(out_json),
                        "--output-md",
                        str(out_md),
                    ],
                    engine=_make_stub_engine(),
                )
            finally:
                __import__("sys").stdout = old_stdout
            self.assertEqual(rc, 0)
            self.assertTrue(out_json.is_file())
            self.assertTrue(out_md.is_file())
            parsed = json.loads(out_json.read_text(encoding="utf-8"))
            self.assertGreaterEqual(parsed["total_returned"], 1)
            self.assertIn("SEC EDGAR Corporate Filing", out_md.read_text(encoding="utf-8"))

    def test_actor_schemas_pricing_and_packaging(self) -> None:
        dataset_schema = json.loads(
            (ROOT_DIR / ".actor" / "dataset_schema.json").read_text(encoding="utf-8")
        )
        # CRITICAL Apify Cloud Build 0.0.1 requirement
        self.assertEqual(dataset_schema["fields"], {})

        actor_json = json.loads(
            (ROOT_DIR / ".actor" / "actor.json").read_text(encoding="utf-8")
        )
        self.assertEqual(actor_json["name"], "sec-edgar-13f-8k-radar-mcp")

        ppe_plan = json.loads(
            (ROOT_DIR / ".actor" / "pay_per_event_plan.json").read_text(encoding="utf-8")
        )
        events = {e["eventName"]: e["priceUsd"] for e in ppe_plan["events"]}
        self.assertEqual(
            events,
            {
                "actor-start": 0.005,
                "sec-edgar-query": 0.01,
                "xbrl-companyfacts-lookup": 0.005,
                "filing-signal-emitted": 0.003,
            },
        )

        glama = json.loads((ROOT_DIR / "glama.json").read_text(encoding="utf-8"))
        self.assertIn("allengoldon", glama["maintainers"])

        pyproject = (ROOT_DIR / "pyproject.toml").read_text(encoding="utf-8")
        self.assertIn('sec-edgar-13f-8k-radar-mcp = "src.main:main"', pyproject)


if __name__ == "__main__":
    unittest.main()
