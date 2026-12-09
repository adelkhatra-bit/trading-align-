"""Regression: the canonical Pine bridge path must not depend on local M1/RSI5 feeds."""
import os
import sys
import unittest
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import align_bot as ab


class PineBridgeWithoutLocalFeedTests(unittest.TestCase):
    def test_fresh_pine_wait_is_processed_when_local_m1_and_rsi5_are_missing(self):
        market = {
            "market": "BTC",
            "require_tv_bridge": True,
            "tv_indicator_mtf": {"available": True},
            # Intentionally no local m1 or r5: Pine/bridge remains the source of truth.
        }
        plan = {
            "available": True,
            "confirmed": False,
            "direction": 1,
            "price": 100.0,
            "reason": "Pine WAIT",
            "entry_bar_time": 1_800_000_000,
            "entry_timeframe": "M1",
        }
        with mock.patch.object(ab, "plan_indicateur", return_value=plan), \
             mock.patch.object(ab, "mode_sans_signal", return_value=False):
            messages = ab.agent("BTC", market, {}, "")

        self.assertTrue(messages)
        self.assertIn("confirmation MTF non validée", messages[0])
        self.assertNotIn("flux M1/RSI5 indisponible", messages[0])


if __name__ == "__main__":
    unittest.main()
