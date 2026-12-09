"""Regression tests for the isolated ALIGN M1/M3/M5 scalp test scanner."""
from __future__ import annotations

import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from align_scalp_test import scan_scalping_setup


NOW = 1_800_000_000


def rising_bars(count, seconds, now, step=0.08, base=100.0, bullish=True):
    end = int(now // seconds) * seconds - seconds
    bars = []
    for index in range(count):
        close = base + (index * step if bullish else -index * step)
        opened = close - 0.03 if bullish else close + 0.03
        bars.append({
            "t": end - (count - 1 - index) * seconds,
            "o": opened, "h": max(opened, close) + 0.12,
            "l": min(opened, close) - 0.12, "c": close,
            "volume_source": "test fixture",
        })
    return bars


class ScalpTestScannerTests(unittest.TestCase):
    def setUp(self):
        self.m1 = rising_bars(100, 60, NOW, step=0.025, base=100)
        self.m3 = rising_bars(40, 180, NOW, step=0.02, base=100)
        self.m5 = rising_bars(40, 300, NOW, step=0.02, base=100)
        # Force the final closed M1 candle to retest EMA9 and close bullish.
        closes = [bar["c"] for bar in self.m1]
        alpha = 2 / 10
        ema = sum(closes[:9]) / 9
        for value in closes[9:]:
            ema = alpha * value + (1 - alpha) * ema
        last = self.m1[-1]
        last["o"] = ema - 0.02
        last["c"] = ema + 0.04
        last["l"] = ema - 0.06
        last["h"] = ema + 0.08
        self.price = last["c"] + 0.01

    def test_long_setup_returns_test_levels_and_never_executable(self):
        result = scan_scalping_setup("BTC", self.m1, self.m3, self.m5, self.price, now=NOW)
        self.assertTrue(result["valid"], result)
        self.assertEqual(result["direction_label"], "LONG")
        self.assertFalse(result["executable"])
        self.assertEqual(result["mode"], "SCALP_TEST_ONLY")
        self.assertLess(result["sl"], result["entry"])
        self.assertGreater(result["tp1"], result["entry"])
        self.assertGreater(result["tp2"], result["tp1"])
        self.assertEqual(result["rr_tp1"], 2.0)
        self.assertEqual(result["rr_tp2"], 3.0)

    def test_short_setup_is_mirrored(self):
        m1 = rising_bars(100, 60, NOW, step=0.025, base=110, bullish=False)
        m3 = rising_bars(40, 180, NOW, step=0.02, base=110, bullish=False)
        m5 = rising_bars(40, 300, NOW, step=0.02, base=110, bullish=False)
        closes = [bar["c"] for bar in m1]
        alpha = 2 / 10
        ema = sum(closes[:9]) / 9
        for value in closes[9:]:
            ema = alpha * value + (1 - alpha) * ema
        last = m1[-1]
        last["o"] = ema + 0.02
        last["c"] = ema - 0.04
        last["h"] = ema + 0.06
        last["l"] = ema - 0.08
        result = scan_scalping_setup("GOLD", m1, m3, m5, last["c"] - 0.01, now=NOW)
        self.assertTrue(result["valid"], result)
        self.assertEqual(result["direction_label"], "SHORT")
        self.assertGreater(result["sl"], result["entry"])
        self.assertLess(result["tp1"], result["entry"])
        self.assertLess(result["tp2"], result["tp1"])

    def test_m1_staleness_fails_closed(self):
        stale = [dict(bar) for bar in self.m1]
        stale[-1]["t"] -= 300
        result = scan_scalping_setup("BTC", stale, self.m3, self.m5, self.price, now=NOW)
        self.assertFalse(result["valid"])
        self.assertIn("M1", result["reason"])

    def test_fresh_m3_m5_conflict_fails_closed(self):
        bearish = rising_bars(40, 180, NOW, step=0.08, base=110, bullish=False)
        result = scan_scalping_setup("BTC", self.m1, bearish, self.m5, self.price, now=NOW)
        self.assertFalse(result["valid"])
        self.assertIn("M3/M5 non alignées", result["reason"])

    def test_missing_m1_retest_fails_closed(self):
        bars = [dict(bar) for bar in self.m1]
        for bar in bars[-3:]:
            bar["l"] = bar["c"] - 0.001
            bar["h"] = bar["c"] + 0.001
            bar["o"] = bar["c"] - 0.001
        result = scan_scalping_setup("BTC", bars, self.m3, self.m5, self.price, now=NOW)
        self.assertFalse(result["valid"])
        self.assertIn("retest M1", result["reason"])

    def test_excessive_price_chase_is_rejected(self):
        result = scan_scalping_setup("BTC", self.m1, self.m3, self.m5, self.price + 5.0, now=NOW)
        self.assertFalse(result["valid"])
        self.assertIn("éloigné", result["reason"])

    def test_forming_candle_is_never_used_as_a_trigger(self):
        bars = [dict(bar) for bar in self.m1] + [{
            "t": int(NOW // 60) * 60, "o": 100, "h": 105, "l": 99,
            "c": 104, "forming": True,
        }]
        result = scan_scalping_setup("BTC", bars, self.m3, self.m5, self.price, now=NOW)
        self.assertTrue(result["valid"], result)
        self.assertEqual(result["trigger_time"], self.m1[-1]["t"] + 60)

    def test_unsupported_market_is_rejected(self):
        result = scan_scalping_setup("NASDAQ", self.m1, self.m3, self.m5, self.price, now=NOW)
        self.assertFalse(result["valid"])
        self.assertIn("BTC/GOLD", result["reason"])


if __name__ == "__main__":
    unittest.main()
