"""Unit tests for DNS-pinned SSRF allowlist, <=8 req/s rate limiter, and retry backoff."""

from __future__ import annotations

import gzip
import io
import json
import unittest
import urllib.error
from email.message import Message
from typing import Any, Dict, List

from src.fetcher import (
    FetchError,
    HttpNotFoundError,
    SSRFBlockedError,
    SafeHttpFetcher,
    validate_and_resolve_sec_url,
    validate_official_sec_url,
)
from src.models import DEFAULT_USER_AGENT, sanitize_user_agent


class _FakeResponse:
    def __init__(
        self,
        body: bytes,
        url: str,
        headers: Optional[Dict[str, str]] = None,
    ) -> None:
        self._body = body
        self._url = url
        msg = Message()
        for k, v in (headers or {}).items():
            msg[k] = v
        self.headers = msg

    def geturl(self) -> str:
        return self._url

    def read(self, amt: int = -1) -> bytes:
        if amt is None or amt < 0:
            return self._body
        return self._body[:amt]

    def __enter__(self) -> "_FakeResponse":
        return self

    def __exit__(self, exc_type: Any, exc: Any, tb: Any) -> None:
        return None


class _FakeOpener:
    def __init__(self, outcomes: List[Any]) -> None:
        self._outcomes = list(outcomes)
        self.requests: List[Any] = []

    def open(self, req: Any, timeout: float = 20.0) -> Any:
        self.requests.append(req)
        outcome = self._outcomes.pop(0)
        if isinstance(outcome, Exception):
            raise outcome
        return outcome


class TestSecFetcher(unittest.TestCase):
    def test_allowlisted_sec_subdomains_and_dns_pinning(self) -> None:
        url, host, pinned = validate_and_resolve_sec_url(
            "https://data.sec.gov/submissions/CIK0000320193.json",
            dns_resolver=lambda h, p: ["23.192.228.80"],
        )
        self.assertEqual(host, "data.sec.gov")
        self.assertEqual(pinned, ["23.192.228.80"])
        self.assertTrue(url.startswith("https://data.sec.gov/"))

        self.assertEqual(
            validate_official_sec_url(
                "https://efts.sec.gov/LATEST/search-index?q=ai",
                dns_resolver=lambda h, p: ["23.192.228.81"],
            ),
            "https://efts.sec.gov/LATEST/search-index?q=ai",
        )

    def test_ssrf_blocks_non_sec_hosts_schemes_and_private_ips(self) -> None:
        public_dns = lambda h, p: ["23.192.228.80"]
        bad_urls = [
            "",
            "http://data.sec.gov/submissions/CIK0000320193.json",
            "https://user:pass@data.sec.gov/submissions/CIK0000320193.json",
            "https://data.sec.gov:8443/submissions/CIK0000320193.json",
            "https://evil-sec.gov/files/company_tickers.json",
            "https://api.fda.gov/device/recall.json",
            "https://127.0.0.1/admin",
            "https://0x7f000001/admin",
            "https://169.254.169.254/latest/meta-data/",
            "https://localhost/test",
        ]
        for bad in bad_urls:
            with self.assertRaises(SSRFBlockedError, msg=f"Should block {bad}"):
                validate_official_sec_url(bad, dns_resolver=public_dns)

        for private_ip in ("127.0.0.1", "10.0.0.5", "172.16.0.1", "192.168.1.1", "169.254.169.254", "::1"):
            with self.assertRaises(SSRFBlockedError):
                validate_official_sec_url(
                    "https://data.sec.gov/submissions/CIK0000320193.json",
                    dns_resolver=lambda h, p, ip=private_ip: [ip],
                )

    def test_rate_limiting_spacing_and_429_retry_after(self) -> None:
        now_box = [100.0]
        sleeps: List[float] = []

        def fake_clock() -> float:
            return now_box[0]

        def fake_sleep(sec: float) -> None:
            sleeps.append(round(sec, 4))
            now_box[0] += sec

        err_headers = Message()
        err_headers["Retry-After"] = "0.5"
        err_429 = urllib.error.HTTPError(
            "https://www.sec.gov/files/company_tickers.json",
            429,
            "Too Many Requests",
            err_headers,
            io.BytesIO(b""),
        )
        gz_payload = gzip.compress(json.dumps({"ok": True}).encode("utf-8"))
        opener = _FakeOpener(
            [
                err_429,
                _FakeResponse(
                    gz_payload,
                    "https://www.sec.gov/files/company_tickers.json",
                    {"Content-Encoding": "gzip"},
                ),
                _FakeResponse(
                    json.dumps({"second": 2}).encode("utf-8"),
                    "https://data.sec.gov/submissions/CIK0000320193.json",
                ),
            ]
        )

        fetcher = SafeHttpFetcher(
            max_retries=2,
            max_requests_per_second=8.0,
            user_agent="DevPulseLabs sec-edgar-test/1.0 contact@devpulselabs.org",
            dns_resolver=lambda h, p: ["23.192.228.80"],
            sleep_fn=fake_sleep,
            clock_fn=fake_clock,
            opener_factory=lambda: opener,
        )

        res1 = fetcher.get_json("https://www.sec.gov/files/company_tickers.json")
        res2 = fetcher.get_json("https://data.sec.gov/submissions/CIK0000320193.json")
        self.assertEqual(res1, {"ok": True})
        self.assertEqual(res2, {"second": 2})
        # Should include 0.125s rate-limit spacing + 0.5s Retry-After backoff
        self.assertTrue(any(abs(s - 0.125) < 1e-4 for s in sleeps))
        self.assertIn(0.5, sleeps)
        # Verify descriptive User-Agent sent
        self.assertEqual(
            opener.requests[0].headers["User-agent"],
            "DevPulseLabs sec-edgar-test/1.0 contact@devpulselabs.org",
        )

    def test_404_and_gzip_bomb_protection(self) -> None:
        err_404 = urllib.error.HTTPError(
            "https://data.sec.gov/submissions/CIK9999999999.json",
            404,
            "Not Found",
            Message(),
            io.BytesIO(b""),
        )
        fetcher_404 = SafeHttpFetcher(
            dns_resolver=lambda h, p: ["23.192.228.80"],
            sleep_fn=lambda _: None,
            opener_factory=lambda: _FakeOpener([err_404]),
        )
        with self.assertRaises(HttpNotFoundError):
            fetcher_404.get_json("https://data.sec.gov/submissions/CIK9999999999.json")

        huge_gz = gzip.compress(b'{"data": "' + b"A" * 5000 + b'"}')
        fetcher_small = SafeHttpFetcher(
            max_response_bytes=1024,
            dns_resolver=lambda h, p: ["23.192.228.80"],
            sleep_fn=lambda _: None,
            opener_factory=lambda: _FakeOpener(
                [
                    _FakeResponse(
                        huge_gz,
                        "https://data.sec.gov/api/xbrl/companyfacts/CIK0000320193.json",
                        {"Content-Encoding": "gzip"},
                    )
                ]
            ),
        )
        with self.assertRaises(FetchError):
            fetcher_small.get_json(
                "https://data.sec.gov/api/xbrl/companyfacts/CIK0000320193.json"
            )

    def test_user_agent_sanitization(self) -> None:
        self.assertEqual(sanitize_user_agent(""), DEFAULT_USER_AGENT)
        self.assertEqual(sanitize_user_agent("curl/8.0"), DEFAULT_USER_AGENT)
        self.assertEqual(
            sanitize_user_agent("AcmeResearch\r\n app/1.0 ops@acme.org"),
            "AcmeResearch app/1.0 ops@acme.org",
        )


if __name__ == "__main__":
    unittest.main()
