"""Unit tests for micro-USD Pay-Per-Event billing ledger."""

from __future__ import annotations

import math
import unittest

from src.billing import (
    BillingLedger,
    EVENT_ACTOR_START,
    EVENT_FILING_SIGNAL_EMITTED,
    EVENT_SEC_EDGAR_QUERY,
    EVENT_XBRL_COMPANYFACTS_LOOKUP,
    normalize_budget_micro_usd,
)


class TestBillingLedger(unittest.TestCase):
    def test_unlimited_budget_with_inf_and_nan(self) -> None:
        self.assertIsNone(normalize_budget_micro_usd(None))
        self.assertIsNone(normalize_budget_micro_usd(float("inf")))
        self.assertIsNone(normalize_budget_micro_usd(float("nan")))
        ledger = BillingLedger(max_budget_usd=float("inf"))
        self.assertTrue(ledger.is_unlimited)
        self.assertTrue(ledger.charge(EVENT_ACTOR_START, 1))
        self.assertTrue(ledger.charge(EVENT_SEC_EDGAR_QUERY, 3))
        self.assertTrue(ledger.charge(EVENT_XBRL_COMPANYFACTS_LOOKUP, 2))
        self.assertTrue(ledger.charge(EVENT_FILING_SIGNAL_EMITTED, 5))
        # 5000 + 30000 + 10000 + 15000 = 60000 micro-USD = $0.06
        self.assertEqual(ledger.total_micro_usd, 60_000)
        self.assertEqual(ledger.total_usd, 0.06)

    def test_finite_budget_soft_stop_and_callback(self) -> None:
        recorded = []
        ledger = BillingLedger(
            max_budget_usd=0.02,
            charge_callback=lambda ev, cnt: recorded.append((ev, cnt)),
        )
        self.assertFalse(ledger.is_unlimited)
        self.assertEqual(ledger.budget_micro_usd, 20_000)
        self.assertTrue(ledger.charge(EVENT_ACTOR_START, 1))       # 5,000
        self.assertTrue(ledger.charge(EVENT_SEC_EDGAR_QUERY, 1))   # 15,000
        self.assertFalse(ledger.charge(EVENT_SEC_EDGAR_QUERY, 1))  # would be 25,000 > 20,000
        self.assertTrue(ledger.budget_stopped)
        self.assertEqual(ledger.total_micro_usd, 15_000)
        self.assertEqual(ledger.remaining_micro_usd(), 5_000)
        self.assertTrue(ledger.charge(EVENT_XBRL_COMPANYFACTS_LOOKUP, 1))  # exact fit 20,000
        self.assertEqual(ledger.total_micro_usd, 20_000)
        self.assertEqual(
            recorded,
            [
                (EVENT_ACTOR_START, 1),
                (EVENT_SEC_EDGAR_QUERY, 1),
                (EVENT_XBRL_COMPANYFACTS_LOOKUP, 1),
            ],
        )

    def test_negative_budget_rejected(self) -> None:
        with self.assertRaises(ValueError):
            normalize_budget_micro_usd(-0.01)

    def test_unknown_event_rejected(self) -> None:
        ledger = BillingLedger()
        with self.assertRaises(ValueError):
            ledger.charge("unknown-event", 1)

    def test_to_dict_precision(self) -> None:
        ledger = BillingLedger(max_budget_usd=0.10)
        ledger.charge(EVENT_ACTOR_START, 1)
        ledger.charge(EVENT_FILING_SIGNAL_EMITTED, 4)
        payload = ledger.to_dict()
        self.assertEqual(payload["currency"], "USD")
        self.assertEqual(payload["pricing_model"], "PAY_PER_EVENT")
        self.assertTrue(math.isclose(payload["total_usd"], 0.017, rel_tol=0, abs_tol=1e-9))
        self.assertTrue(math.isclose(payload["remaining_usd"], 0.083, rel_tol=0, abs_tol=1e-9))


if __name__ == "__main__":
    unittest.main()
