"""Apify Actor and local CLI / MCP entrypoint for SEC EDGAR 8-K/10-K/13F/Form 4 & XBRL Radar."""

from __future__ import annotations

import argparse
import asyncio
import json
import os
import sys
from pathlib import Path
from typing import Any, Dict, Optional, Sequence

from src.engine import RadarEngine
from src.mcp_server import run_mcp_http, run_mcp_stdio
from src.models import DEFAULT_FORMS, RadarConfig, SUPPORTED_SOURCES


def build_arg_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="sec-edgar-13f-8k-radar-mcp",
        description=(
            "Query official US SEC EDGAR JSON APIs (company_tickers, submissions, "
            "XBRL companyfacts, EFTS search-index) for 8-K, 10-K, 10-Q, 13F-HR, and Form 4 "
            "corporate filings with Zero-PII scrubbing and 0-100 materiality scoring."
        ),
    )
    parser.add_argument(
        "--tickers",
        type=str,
        default="",
        help="Comma-separated US public company tickers (e.g., AAPL,MSFT,NVDA).",
    )
    parser.add_argument(
        "--ciks",
        type=str,
        default="",
        help="Comma-separated SEC CIK identifiers (e.g., 0000320193).",
    )
    parser.add_argument(
        "--query",
        type=str,
        default="",
        help="Full-text search query for efts.sec.gov/LATEST/search-index.",
    )
    parser.add_argument(
        "--keywords",
        type=str,
        default="",
        help="Comma-separated additional relevance keywords.",
    )
    parser.add_argument(
        "--forms",
        type=str,
        default=",".join(DEFAULT_FORMS),
        help="Comma-separated SEC form types (e.g., 8-K,10-K,10-Q,13F-HR,4).",
    )
    parser.add_argument(
        "--eight-k-items",
        type=str,
        default="",
        help="Optional comma-separated Form 8-K item codes (e.g., 1.01,2.02,5.02).",
    )
    parser.add_argument(
        "--sources",
        type=str,
        default=",".join(SUPPORTED_SOURCES),
        help="Comma-separated SEC sources: submissions,efts,xbrl_companyfacts.",
    )
    parser.add_argument(
        "--lookback-days",
        type=int,
        default=90,
        help="Recent filing window in days (0 disables date filter).",
    )
    parser.add_argument(
        "--no-xbrl",
        action="store_true",
        help="Disable XBRL companyfacts enrichment.",
    )
    parser.add_argument(
        "--max-companies",
        type=int,
        default=5,
        help="Maximum companies queried via submissions and XBRL (1-25).",
    )
    parser.add_argument(
        "--max-pages-per-source",
        type=int,
        default=2,
        help="Maximum EFTS search pages (1-5).",
    )
    parser.add_argument(
        "--max-output-items",
        type=int,
        default=30,
        help="Maximum ranked corporate filing signals to return (1-200).",
    )
    parser.add_argument(
        "--user-agent",
        type=str,
        default="",
        help="Optional descriptive SEC Fair Access User-Agent header.",
    )
    parser.add_argument(
        "--max-budget-usd",
        type=float,
        default=None,
        help="Optional finite PPE budget cap in USD.",
    )
    parser.add_argument(
        "--format",
        choices=("json", "markdown"),
        default="json",
        help="Stdout format for local CLI execution.",
    )
    parser.add_argument(
        "--output-json",
        type=str,
        default=None,
        help="Optional file path to write the full JSON report.",
    )
    parser.add_argument(
        "--output-md",
        type=str,
        default=None,
        help="Optional file path to write SEC_FILING_BRIEF.md.",
    )
    parser.add_argument(
        "--mcp",
        action="store_true",
        help="Run as a JSON-RPC 2.0 stdio Model Context Protocol (MCP) server.",
    )
    parser.add_argument(
        "--mcp-http",
        action="store_true",
        help="Run as a Hosted JSON-RPC 2.0 HTTP MCP server (default 127.0.0.1:8080).",
    )
    parser.add_argument(
        "--http-host",
        type=str,
        default="127.0.0.1",
        help="Bind host for --mcp-http mode.",
    )
    parser.add_argument(
        "--http-port",
        type=int,
        default=8080,
        help="Bind port for --mcp-http mode.",
    )
    return parser


def _config_from_cli_args(args: argparse.Namespace) -> RadarConfig:
    raw: Dict[str, Any] = {
        "tickers": args.tickers,
        "ciks": args.ciks,
        "query": args.query,
        "keywords": args.keywords,
        "forms": args.forms,
        "eight_k_items": args.eight_k_items,
        "sources": args.sources,
        "lookback_days": args.lookback_days,
        "include_xbrl_facts": not args.no_xbrl,
        "max_companies": args.max_companies,
        "max_pages_per_source": args.max_pages_per_source,
        "max_output_items": args.max_output_items,
        "user_agent": args.user_agent,
    }
    if args.max_budget_usd is not None:
        raw["max_budget_usd"] = args.max_budget_usd

    return RadarConfig.from_input(
        raw,
        env_max_charge_usd=os.environ.get("ACTOR_MAX_TOTAL_CHARGE_USD"),
        env_user_agent=os.environ.get("SEC_EDGAR_USER_AGENT"),
    )


def run_cli(
    argv: Optional[Sequence[str]] = None,
    engine: Optional[RadarEngine] = None,
) -> int:
    """Execute the standalone CLI, stdio MCP server, or HTTP MCP server."""
    parser = build_arg_parser()
    args = parser.parse_args(argv)

    if args.mcp:
        return run_mcp_stdio(engine=engine)
    if args.mcp_http:
        return run_mcp_http(host=args.http_host, port=args.http_port, engine=engine)

    config = _config_from_cli_args(args)
    active_engine = engine or RadarEngine()
    result = active_engine.run(config)
    summary = result.to_summary_dict()

    if args.output_json:
        out_json = Path(args.output_json)
        out_json.parent.mkdir(parents=True, exist_ok=True)
        out_json.write_text(
            json.dumps(summary, indent=2, ensure_ascii=True) + "\n",
            encoding="utf-8",
        )

    if args.output_md:
        out_md = Path(args.output_md)
        out_md.parent.mkdir(parents=True, exist_ok=True)
        out_md.write_text(result.markdown_brief, encoding="utf-8")

    if args.format == "markdown":
        sys.stdout.write(result.markdown_brief)
    else:
        sys.stdout.write(json.dumps(summary, indent=2, ensure_ascii=True) + "\n")
    sys.stdout.flush()
    return 0


async def run_apify_actor() -> None:
    """Run inside the Apify platform runtime (Batch Actor or Standby Hosted MCP)."""
    from apify import Actor  # type: ignore[import-not-found]

    async with Actor:
        if os.environ.get("APIFY_META_ORIGIN", "").strip().upper() == "STANDBY":
            standby_port = int(os.environ.get("ACTOR_STANDBY_PORT", "8080"))
            Actor.log.info(
                f"Starting SEC EDGAR Hosted MCP HTTP server on 0.0.0.0:{standby_port}"
            )
            await asyncio.to_thread(run_mcp_http, "0.0.0.0", standby_port, RadarEngine())
            return

        raw_input = await Actor.get_input() or {}
        config = RadarConfig.from_input(
            raw_input,
            env_max_charge_usd=os.environ.get("ACTOR_MAX_TOTAL_CHARGE_USD"),
            env_user_agent=os.environ.get("SEC_EDGAR_USER_AGENT"),
        )
        engine = RadarEngine()
        result = await asyncio.to_thread(engine.run, config)

        charge_fn = getattr(Actor, "charge", None)
        if callable(charge_fn):
            for event_name, count in result.billing.get("events", {}).items():
                if count > 0:
                    try:
                        await charge_fn(event_name=event_name, count=int(count))
                    except Exception as exc:  # pragma: no cover - platform SDK fallback
                        Actor.log.warning(
                            f"PPE charge warning for {event_name} x{count}: {exc}"
                        )

        if result.signals:
            await Actor.push_data([item.to_dict() for item in result.signals])

        await Actor.set_value("OUTPUT", result.to_summary_dict())
        await Actor.set_value(
            "SEC_FILING_BRIEF.md",
            result.markdown_brief,
            content_type="text/markdown",
        )
        Actor.log.info(
            f"Completed SEC EDGAR Radar run: scanned={result.total_scanned}, "
            f"returned={result.total_returned}, total_usd={result.billing.get('total_usd')}"
        )


def _should_use_apify_runtime(argv: Sequence[str]) -> bool:
    if argv:
        return False
    if os.environ.get("APIFY_IS_AT_HOME", "").strip().lower() in ("1", "true", "yes"):
        return True
    try:
        import apify  # noqa: F401  # type: ignore[import-not-found]
    except ImportError:
        return False
    return bool(os.environ.get("APIFY_DEFAULT_KEY_VALUE_STORE_ID"))


def main(argv: Optional[Sequence[str]] = None) -> int:
    effective_argv = list(sys.argv[1:] if argv is None else argv)
    if _should_use_apify_runtime(effective_argv):
        asyncio.run(run_apify_actor())
        return 0
    return run_cli(effective_argv)


if __name__ == "__main__":
    raise SystemExit(main())
