"""Hosted HTTP and JSON-RPC 2.0 stdio MCP Server for SEC EDGAR 8-K/10-K/13F/Form 4 & XBRL Radar."""

from __future__ import annotations

import json
import os
import sys
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any, Dict, IO, List, Mapping, Optional

from src import __version__
from src.engine import RadarEngine
from src.models import RadarConfig, parse_optional_budget_usd
from src.sources import get_supported_sources_catalog

MCP_PROTOCOL_VERSION: str = "2024-11-05"
PACKAGE_ROOT: Path = Path(__file__).resolve().parent.parent


def _load_pricing_plan() -> Dict[str, Any]:
    plan_path = PACKAGE_ROOT / ".actor" / "pay_per_event_plan.json"
    if plan_path.is_file():
        return json.loads(plan_path.read_text(encoding="utf-8"))
    return {"pricingModel": "PAY_PER_EVENT", "events": []}


TOOL_DEFINITIONS: List[Dict[str, Any]] = [
    {
        "name": "search_sec_edgar_filings",
        "description": (
            "Query official US SEC EDGAR public JSON APIs (company_tickers.json, submissions, "
            "EFTS search-index, and XBRL companyfacts) for 8-K material events, 10-K/10-Q reports, "
            "13F-HR institutional holdings, and Form 4 corporate disclosures with 0-100 materiality "
            "scoring and Zero-PII compliance."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "tickers": {
                    "type": "array",
                    "items": {"type": "string"},
                    "description": "US public company tickers (for example: ['AAPL', 'NVDA']).",
                },
                "ciks": {
                    "type": "array",
                    "items": {"type": "string"},
                    "description": "SEC CIK identifiers (for example: ['0000320193']).",
                },
                "query": {
                    "type": "string",
                    "description": "Full-text search query for efts.sec.gov/LATEST/search-index.",
                    "default": "",
                },
                "keywords": {
                    "type": "array",
                    "items": {"type": "string"},
                    "description": "Additional relevance keywords.",
                },
                "forms": {
                    "type": "array",
                    "items": {"type": "string"},
                    "description": "SEC form codes (for example: ['8-K', '10-K', '13F-HR', '4']).",
                },
                "eight_k_items": {
                    "type": "array",
                    "items": {"type": "string"},
                    "description": "Optional Form 8-K item codes (for example: ['1.01', '2.02', '5.02']).",
                },
                "sources": {
                    "type": "array",
                    "items": {"type": "string"},
                    "description": "Subset of ['submissions', 'efts', 'xbrl_companyfacts'].",
                },
                "lookback_days": {
                    "type": "integer",
                    "description": "Filing window in days (0 = all recent submissions).",
                    "default": 90,
                },
                "include_xbrl_facts": {
                    "type": "boolean",
                    "description": "Attach US-GAAP XBRL fundamentals for matched companies.",
                    "default": True,
                },
                "max_companies": {
                    "type": "integer",
                    "description": "Max companies queried via submissions & XBRL (1-25).",
                    "default": 5,
                },
                "max_pages_per_source": {
                    "type": "integer",
                    "description": "Max EFTS search pages (1-5).",
                    "default": 2,
                },
                "max_output_items": {
                    "type": "integer",
                    "description": "Max scored signals returned (1-200).",
                    "default": 30,
                },
                "max_budget_usd": {
                    "type": "number",
                    "description": "Optional finite PPE budget cap in USD.",
                },
            },
        },
    },
    {
        "name": "lookup_company_xbrl_facts",
        "description": (
            "Fetch latest Zero-PII US-GAAP / DEI XBRL corporate financial fundamentals "
            "(Revenue, Operating Income, Net Income, Assets, Liabilities, Cash, Equity, Diluted EPS, "
            "Shares Outstanding, plus YoY % change) from data.sec.gov/api/xbrl/companyfacts/CIK{cik}.json."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "ticker_or_cik": {
                    "type": "string",
                    "description": "Public company ticker (e.g., AAPL) or 10-digit CIK (e.g., 0000320193).",
                },
                "max_budget_usd": {
                    "type": "number",
                    "description": "Optional finite PPE budget cap in USD.",
                },
            },
            "required": ["ticker_or_cik"],
        },
    },
    {
        "name": "get_sec_filing_brief",
        "description": (
            "Generate SEC_FILING_BRIEF.md executive Markdown summary covering prioritized 8-K, "
            "10-K/10-Q, 13F-HR, and Form 4 filings alongside US-GAAP XBRL financial highlights."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "tickers": {"type": "array", "items": {"type": "string"}},
                "ciks": {"type": "array", "items": {"type": "string"}},
                "query": {"type": "string", "default": ""},
                "forms": {"type": "array", "items": {"type": "string"}},
                "eight_k_items": {"type": "array", "items": {"type": "string"}},
                "lookback_days": {"type": "integer", "default": 90},
                "max_output_items": {"type": "integer", "default": 15},
            },
        },
    },
    {
        "name": "list_sec_edgar_sources",
        "description": (
            "List official US SEC EDGAR JSON APIs, supported form codes, 8-K item reference table, "
            "Zero-PII & DNS-pinned SSRF compliance controls, and DevPulse Labs ecosystem links."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {},
        },
    },
]


RESOURCE_DEFINITIONS: List[Dict[str, Any]] = [
    {
        "uri": "sec-edgar-radar://sources",
        "name": "Official SEC EDGAR Endpoints & Compliance",
        "description": "Allowlisted sec.gov JSON APIs, 8-K items, Zero-PII/SSRF controls, and DevPulse links.",
        "mimeType": "application/json",
    },
    {
        "uri": "sec-edgar-radar://pricing",
        "name": "Pay-Per-Event Pricing Plan",
        "description": "Apify Pay-Per-Event (PPE) event definitions and USD rates.",
        "mimeType": "application/json",
    },
]


class SecEdgarRadarMcpServer:
    """Stateless JSON-RPC 2.0 MCP Server wrapping RadarEngine (stdio + HTTP)."""

    def __init__(self, engine: Optional[RadarEngine] = None) -> None:
        self._engine = engine or RadarEngine()

    def handle_request(self, request: Mapping[str, Any]) -> Optional[Dict[str, Any]]:
        if not isinstance(request, Mapping):
            return self._error(None, -32600, "Invalid Request: expected JSON object.")

        req_id = request.get("id")
        method = request.get("method")
        params = request.get("params") if isinstance(request.get("params"), Mapping) else {}

        if not isinstance(method, str) or not method:
            return self._error(req_id, -32600, "Invalid Request: missing method.")

        if method.startswith("notifications/"):
            return None

        if method == "initialize":
            return self._result(
                req_id,
                {
                    "protocolVersion": MCP_PROTOCOL_VERSION,
                    "capabilities": {
                        "tools": {"listChanged": False},
                        "resources": {"subscribe": False, "listChanged": False},
                    },
                    "serverInfo": {
                        "name": "sec-edgar-13f-8k-radar-mcp",
                        "version": __version__,
                    },
                },
            )

        if method == "ping":
            return self._result(req_id, {})

        if method == "tools/list":
            return self._result(req_id, {"tools": TOOL_DEFINITIONS})

        if method == "tools/call":
            return self._handle_tool_call(req_id, params)

        if method == "resources/list":
            return self._result(req_id, {"resources": RESOURCE_DEFINITIONS})

        if method == "resources/read":
            return self._handle_resource_read(req_id, params)

        return self._error(req_id, -32601, f"Method not found: {method}")

    def _handle_tool_call(
        self, req_id: Any, params: Mapping[str, Any]
    ) -> Dict[str, Any]:
        tool_name = str(params.get("name") or "").strip()
        arguments = params.get("arguments")
        if arguments is None:
            arguments = {}
        if not isinstance(arguments, Mapping):
            return self._error(req_id, -32602, "Tool arguments must be a JSON object.")

        if tool_name == "list_sec_edgar_sources":
            payload = get_supported_sources_catalog()
            return self._result(
                req_id,
                {
                    "content": [
                        {
                            "type": "text",
                            "text": json.dumps(payload, indent=2, ensure_ascii=True),
                        }
                    ],
                    "structuredContent": payload,
                    "isError": False,
                },
            )

        if tool_name == "search_sec_edgar_filings":
            config = RadarConfig.from_input(
                arguments,
                env_user_agent=os.environ.get("SEC_EDGAR_USER_AGENT"),
            )
            result = self._engine.run(config)
            summary = result.to_summary_dict()
            return self._result(
                req_id,
                {
                    "content": [
                        {
                            "type": "text",
                            "text": json.dumps(summary, indent=2, ensure_ascii=True),
                        }
                    ],
                    "structuredContent": summary,
                    "isError": False,
                },
            )

        if tool_name == "lookup_company_xbrl_facts":
            target = str(
                arguments.get("ticker_or_cik")
                or arguments.get("tickerOrCik")
                or arguments.get("ticker")
                or arguments.get("cik")
                or ""
            ).strip()
            if not target:
                return self._error(
                    req_id, -32602, "Missing required argument: ticker_or_cik."
                )
            budget_usd = parse_optional_budget_usd(
                arguments.get("max_budget_usd", arguments.get("maxBudgetUsd"))
            )
            user_agent = str(
                arguments.get("user_agent")
                or arguments.get("userAgent")
                or os.environ.get("SEC_EDGAR_USER_AGENT")
                or ""
            ).strip()
            try:
                detail = self._engine.lookup_company_xbrl(
                    ticker_or_cik=target,
                    max_budget_usd=budget_usd,
                    user_agent=user_agent,
                )
            except Exception as exc:
                return self._result(
                    req_id,
                    {
                        "content": [
                            {
                                "type": "text",
                                "text": f"Error looking up XBRL facts for '{target}': {exc}",
                            }
                        ],
                        "isError": True,
                    },
                )
            return self._result(
                req_id,
                {
                    "content": [
                        {
                            "type": "text",
                            "text": json.dumps(detail, indent=2, ensure_ascii=True),
                        }
                    ],
                    "structuredContent": detail,
                    "isError": False,
                },
            )

        if tool_name == "get_sec_filing_brief":
            config = RadarConfig.from_input(
                arguments,
                env_user_agent=os.environ.get("SEC_EDGAR_USER_AGENT"),
            )
            result = self._engine.run(config)
            return self._result(
                req_id,
                {
                    "content": [{"type": "text", "text": result.markdown_brief}],
                    "structuredContent": {
                        "run_timestamp": result.run_timestamp,
                        "total_returned": result.total_returned,
                        "billing": result.billing,
                        "markdown_brief": result.markdown_brief,
                    },
                    "isError": False,
                },
            )

        return self._error(req_id, -32602, f"Unknown tool: {tool_name}")

    def _handle_resource_read(
        self, req_id: Any, params: Mapping[str, Any]
    ) -> Dict[str, Any]:
        uri = str(params.get("uri") or "").strip()
        if uri == "sec-edgar-radar://sources":
            text = json.dumps(get_supported_sources_catalog(), indent=2, ensure_ascii=True)
            return self._result(
                req_id,
                {
                    "contents": [
                        {"uri": uri, "mimeType": "application/json", "text": text}
                    ]
                },
            )
        if uri == "sec-edgar-radar://pricing":
            text = json.dumps(_load_pricing_plan(), indent=2, ensure_ascii=True)
            return self._result(
                req_id,
                {
                    "contents": [
                        {"uri": uri, "mimeType": "application/json", "text": text}
                    ]
                },
            )
        return self._error(req_id, -32602, f"Unknown resource URI: {uri}")

    def serve_stdio(
        self,
        stdin: Optional[IO[str]] = None,
        stdout: Optional[IO[str]] = None,
    ) -> None:
        in_stream = stdin or sys.stdin
        out_stream = stdout or sys.stdout

        for raw_line in in_stream:
            line = raw_line.strip()
            if not line:
                continue
            try:
                request = json.loads(line)
            except json.JSONDecodeError as exc:
                resp = self._error(None, -32700, f"Parse error: {exc}")
                out_stream.write(json.dumps(resp, ensure_ascii=True) + "\n")
                out_stream.flush()
                continue

            response = self.handle_request(request)
            if response is not None:
                out_stream.write(json.dumps(response, ensure_ascii=True) + "\n")
                out_stream.flush()

    @staticmethod
    def _result(req_id: Any, result: Dict[str, Any]) -> Dict[str, Any]:
        return {"jsonrpc": "2.0", "id": req_id, "result": result}

    @staticmethod
    def _error(req_id: Any, code: int, message: str) -> Dict[str, Any]:
        return {
            "jsonrpc": "2.0",
            "id": req_id,
            "error": {"code": code, "message": message},
        }


def make_mcp_http_server(
    host: str = "127.0.0.1",
    port: int = 8080,
    engine: Optional[RadarEngine] = None,
) -> ThreadingHTTPServer:
    """Create a Hosted/Streamable JSON-RPC 2.0 HTTP server wrapping SecEdgarRadarMcpServer."""
    mcp = SecEdgarRadarMcpServer(engine=engine)

    class _McpHttpHandler(BaseHTTPRequestHandler):
        def log_message(self, format: str, *args: Any) -> None:  # noqa: A002
            return

        def _send_json(self, status: int, payload: Any) -> None:
            body = json.dumps(payload, ensure_ascii=True).encode("utf-8")
            self.send_response(status)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def do_GET(self) -> None:  # noqa: N802
            if self.path in ("/", "/health", "/healthz"):
                self._send_json(
                    200,
                    {
                        "status": "ok",
                        "server": "sec-edgar-13f-8k-radar-mcp",
                        "version": __version__,
                        "mcp_endpoint": "/mcp",
                    },
                )
                return
            self._send_json(404, {"error": "Not found"})

        def do_POST(self) -> None:  # noqa: N802
            if self.path not in ("/mcp", "/"):
                self._send_json(404, {"error": "Not found"})
                return
            try:
                length = int(self.headers.get("Content-Length", "0"))
            except ValueError:
                self._send_json(400, {"error": "Invalid Content-Length"})
                return
            if length <= 0 or length > 1_048_576:
                self._send_json(400, {"error": "Invalid request body size"})
                return
            raw = self.rfile.read(length)
            try:
                req_obj = json.loads(raw.decode("utf-8"))
            except (UnicodeDecodeError, json.JSONDecodeError) as exc:
                self._send_json(
                    400,
                    {"jsonrpc": "2.0", "id": None, "error": {"code": -32700, "message": f"Parse error: {exc}"}},
                )
                return
            resp = mcp.handle_request(req_obj)
            if resp is None:
                self.send_response(204)
                self.end_headers()
                return
            self._send_json(200, resp)

    return ThreadingHTTPServer((host, port), _McpHttpHandler)


def run_mcp_stdio(engine: Optional[RadarEngine] = None) -> int:
    server = SecEdgarRadarMcpServer(engine=engine)
    server.serve_stdio()
    return 0


def run_mcp_http(
    host: str = "127.0.0.1",
    port: int = 8080,
    engine: Optional[RadarEngine] = None,
) -> int:
    httpd = make_mcp_http_server(host=host, port=port, engine=engine)
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        httpd.server_close()
    return 0
