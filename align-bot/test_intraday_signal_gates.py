import os
import time
import unittest
from unittest import mock

import align_bot as ab


def candle(ts, close=100.0):
    return {"t": int(ts), "o": close, "h": close + 0.5, "l": close - 0.5, "c": close}


def pine_context(strategy="SCALPING", direction=1, h1=-1, h4=-1, m5="LONG", m15="LONG"):
    return {
        "require_tv_bridge": True,
        "plan_tv": {
            "available": True, "confirmed": True, "direction": direction,
            "strategy": strategy, "entry_timeframe": "M1" if strategy == "SCALPING" else "M5",
        },
        "tv_indicator_mtf": {
            "available": True,
            "snapshots": {
                "M15": {
                    "fresh": True, "robotFresh": True,
                    "robotV12": {"lecture_5m": m5, "lecture_15m": m15},
                },
                "H1": {"fresh": True, "direction": h1},
                "H4": {"fresh": True, "direction": h4},
            },
        },
    }


class LiveIntradayStrategyTests(unittest.TestCase):
    def test_gold_scalping_ignores_h1_h4_but_rejects_m5_m15_bridge_conflict(self):
        ctx = pine_context("SCALPING", h1=-1, h4=-1)
        self.assertEqual(
            ab.direction_confirmee_marche_live("GOLD", [0] * 11, 1, ctx, "SCALPING"),
            1,
        )
        ctx["tv_indicator_mtf"]["snapshots"]["M15"]["robotV12"]["lecture_5m"] = "SHORT"
        self.assertEqual(
            ab.direction_confirmee_marche_live("GOLD", [0] * 11, 1, ctx, "SCALPING"),
            0,
        )

    def test_gold_day_ignores_h1_h4_and_accepts_pine_direction_without_local_votes(self):
        ctx = pine_context("DAY", h1=-1, h4=-1)
        self.assertEqual(
            ab.direction_confirmee_marche_live("GOLD", [0] * 11, 1, ctx, "DAY"),
            1,
        )

    def test_btc_intraday_ignores_h1_h4_but_rejects_explicit_m5_m15_conflict(self):
        ctx = pine_context("DAY", h1=-1, h4=-1)
        self.assertEqual(
            ab.direction_confirmee_marche_live("BTC", [0] * 11, 1, ctx, "DAY"),
            1,
        )
        ctx["tv_indicator_mtf"]["snapshots"]["M15"]["robotV12"]["lecture_15m"] = "SHORT"
        self.assertEqual(
            ab.direction_confirmee_marche_live("BTC", [0] * 11, 1, ctx, "DAY"),
            0,
        )

    def test_btc_swing_keeps_fresh_h1_and_nonopposing_h4_bridge_checks(self):
        ctx = pine_context("SWING", h1=1, h4=0)
        self.assertEqual(
            ab.direction_confirmee_marche_live("BTC", [0] * 11, 1, ctx, "SWING"),
            1,
        )
        ctx["tv_indicator_mtf"]["snapshots"]["H1"]["direction"] = -1
        self.assertEqual(
            ab.direction_confirmee_marche_live("BTC", [0] * 11, 1, ctx, "SWING"),
            0,
        )
        ctx["tv_indicator_mtf"]["snapshots"]["H1"]["direction"] = 1
        ctx["tv_indicator_mtf"]["snapshots"]["H4"]["direction"] = -1
        self.assertEqual(
            ab.direction_confirmee_marche_live("BTC", [0] * 11, 1, ctx, "SWING"),
            0,
        )

    def test_live_analyse_uses_confirmed_pine_direction_over_legacy_local_vote(self):
        now = int(time.time())
        plan = {
            "available": True, "confirmed": True, "direction": 1, "strategy": "DAY",
            "price": 102.0, "entry": 101.0, "sl": 99.0, "tp1": 105.0, "tp2": 108.0,
            "zone_low": 100.0, "zone_high": 103.0, "decision": 101.0,
            "entry_timeframe": "M5",
        }
        raw = {
            "dirs": [-1] * 11, "dirs_cloturees": [-1] * 11,
            "dirPlan": 0, "confirme": 0, "dirW": 1,
            "m1": [candle(now - 10, 102.0)], "b3": [], "b5": [], "b15": [],
            "atr": 1.0, "atr5": 1.0, "t": now, "zone_pine": None,
        }
        with mock.patch.dict(os.environ, {"ALIGN_REQUIRE_TV_BRIDGE": "1"}), \
             mock.patch.object(ab, "analyser", return_value=raw), \
             mock.patch.object(ab, "fetch_tv_mtf", return_value={"available": True, "snapshots": {}}), \
             mock.patch.object(ab, "fusionne_lectures_tradingview", return_value=None), \
             mock.patch.object(ab, "plan_indicateur", return_value=plan), \
             mock.patch.object(ab, "direction_confirmee_marche_live", return_value=1), \
             mock.patch.object(ab, "entree_sniper", return_value=(None, "test")), \
             mock.patch.object(ab, "tendance_armee", side_effect=lambda r, cle: r), \
             mock.patch.object(ab, "annonce_proche", return_value=None), \
             mock.patch.object(ab, "news_txt", return_value=""), \
             mock.patch.object(ab, "contexte_macro", return_value={}):
            result = ab.analyse_marche({}, ab.MARCHES["GOLD"])
        self.assertEqual(result["dirPlan"], 1)
        self.assertEqual(result["confirme"], 1)
        self.assertEqual(result["strat"], "DAY")
        self.assertEqual(result["plan_tv"], plan)


if __name__ == "__main__":
    unittest.main()
