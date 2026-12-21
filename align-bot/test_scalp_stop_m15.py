"""Stop structurel M15 : le SL long se place sous le swing M15 récent, pas sous une bougie M1."""
from __future__ import annotations

import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from align_scalp_test import scan_scalping_setup
from test_align_scalp_test import NOW, ScalpTestScannerTests, rising_bars


class StopM15Tests(unittest.TestCase):
    def setUp(self):
        fixture = ScalpTestScannerTests("test_long_setup_returns_test_levels_and_never_executable")
        fixture.setUp()
        self.m1, self.m3, self.m5, self.price = fixture.m1, fixture.m3, fixture.m5, fixture.price
        self.m15 = rising_bars(40, 900, NOW, step=0.1, base=self.price - 0.1 * 39)

    def test_long_stop_uses_m15_swing_when_m15_provided(self):
        result = scan_scalping_setup("BTC", self.m1, self.m3, self.m5, self.price, now=NOW, m15=self.m15)
        self.assertTrue(result["valid"], result)
        self.assertEqual(result["stop_basis"], "M15")
        swing_low = min(bar["l"] for bar in self.m15[-5:])
        self.assertLess(result["sl"], swing_low)
        self.assertGreater(result["risk"], 0)
        self.assertLess(result["sl"], result["entry"])

    def test_falls_back_to_m1_when_m15_missing(self):
        result = scan_scalping_setup("BTC", self.m1, self.m3, self.m5, self.price, now=NOW)
        self.assertEqual(result.get("stop_basis"), "M1")


if __name__ == "__main__":
    unittest.main()
