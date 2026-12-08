import os
import time
import unittest
from unittest import mock

import align_bot as ab


def candle(ts, close=100.0):
    return {"t": int(ts), "o": close, "h": close + 0.5, "l": close - 0.5, "c": close}


def gold_live_context(now, strategy="SCALPING"):
    plan = {
        "available": True, "confirmed": True, "direction": 1, "strategy": strategy,
        "price": 102.0, "entry": 101.0, "sl": 99.0, "tp1": 105.0, "tp2": 108.0,
        "zone_low": 100.0, "zone_high": 103.0, "decision": 101.0,
        "entry_timeframe": "M1" if strategy == "SCALPING" else "M5",
    }
    return {
        "require_tv_bridge": True,
        "plan_tv": plan,
        "tv_indicator_mtf": {
            "available": True,
            "snapshots": {
                "M15": {
                    "fresh": True, "robotFresh": True,
                    "robotV12": {
                        "lecture_5m": "LONG", "lecture_15m": "LONG",
                        "lecture_60m": "SHORT",
                    },
                },
                "H1": {"fresh": True, "direction": -1},
                "H4": {"fresh": True, "direction": -1},
            },
        },
        "dirW": 1,
        "m1": [candle(now - 60, 101.0), candle(now - 10, 102.0)],
        "b3": [candle(now - 540, 100.0), candle(now - 360, 101.0)],
        "b5": [candle(now - 900, 100.0), candle(now - 600, 101.0), candle(now - 300, 101.5)],
        "b15": [candle(now - 2700, 100.0), candle(now - 1800, 101.0), candle(now - 900, 101.5)],
        "atr5": 1.0,
        "atr": 1.0,
    }


class LiveIntradayStrategyTests(unittest.TestCase):
    def test_gold_scalping_ignores_h1_h4_but_requires_m15_m5_m3_m1(self):
        dirs = [1] * 11
        dirs[7], dirs[9] = -1, -1
        strategy, status, _ = ab.strategie_alignement_live(
            dirs, 1, 1, "GOLD", "SCALPING"
        )
        self.assertEqual((strategy, status), ("SCALPING", "CONFIRMÉ"))
        dirs[1] = -1
        self.assertEqual(
            ab.strategie_alignement_live(dirs, 1, 1, "GOLD", "SCALPING")[1],
            "EN ATTENTE",
        )

    def test_gold_day_uses_m15_m5_without_h1_h4_veto(self):
        dirs = [0] * 11
        dirs[2], dirs[4], dirs[7], dirs[9] = 1, 1, -1, -1
        self.assertEqual(
            ab.strategie_alignement_live(dirs, 1, 1, "GOLD", "DAY")[:2],
            ("DAY", "CONFIRMÉ"),
        )
        dirs[2] = -1
        self.assertEqual(
            ab.strategie_alignement_live(dirs, 1, 1, "GOLD", "DAY")[1],
            "EN ATTENTE",
        )

    def test_btc_intraday_ignores_h1_h4_but_keeps_daily_guard(self):
        dirs = [1] * 11
        dirs[7], dirs[9] = -1, -1
        self.assertEqual(
            ab.strategie_alignement_live(dirs, 1, 1, "BTC", "DAY")[:2],
            ("DAY", "CONFIRMÉ"),
        )
        dirs[10] = -1
        self.assertEqual(
            ab.strategie_alignement_live(dirs, 1, 1, "BTC", "DAY")[1],
            "EN ATTENTE",
        )

    def test_btc_swing_keeps_d1_h1_h4_and_weekly_guards(self):
        dirs = [0] * 11
        dirs[10], dirs[7], dirs[9] = 1, 1, 0
        self.assertEqual(
            ab.strategie_alignement_live(dirs, 1, 1, "BTC", "SWING")[:2],
            ("SWING", "CONFIRMÉ"),
        )
        dirs[9] = -1
        self.assertEqual(
            ab.strategie_alignement_live(dirs, 1, 1, "BTC", "SWING")[1],
            "EN ATTENTE",
        )
        dirs[9] = 0
        self.assertEqual(
            ab.strategie_alignement_live(dirs, 1, -1, "BTC", "SWING")[1],
            "EN ATTENTE",
        )

    def test_gold_live_bridge_checks_m5_m15_and_ignores_h1_h4(self):
        now = int(time.time())
        ctx = gold_live_context(now, "SCALPING")
        dirs = [1] * 11
        dirs[7], dirs[9] = -1, -1
        self.assertEqual(
            ab.direction_confirmee_marche_live(
                "GOLD", dirs, 1, ctx, strategy_hint="SCALPING", now_ts=now
            ),
            1,
        )
        ctx["tv_indicator_mtf"]["snapshots"]["M15"]["robotV12"]["lecture_5m"] = "SHORT"
        self.assertEqual(
            ab.direction_confirmee_marche_live(
                "GOLD", dirs, 1, ctx, strategy_hint="SCALPING", now_ts=now
            ),
            0,
        )

    def test_btc_swing_bridge_requires_fresh_h1_and_nonopposing_h4(self):
        dirs = [0] * 11
        dirs[10], dirs[7], dirs[9] = 1, 1, 0
        ctx = {
            "require_tv_bridge": True,
            "plan_tv": {"available": True, "confirmed": True, "direction": 1, "strategy": "SWING"},
            "tv_indicator_mtf": {
                "available": True,
                "snapshots": {
                    "M15": {"fresh": True, "robotFresh": True, "robotV12": {"lecture_5m": "SHORT"}},
                    "H1": {"fresh": True, "direction": 1},
                    "H4": {"fresh": True, "direction": 0},
                },
            },
            "dirW": 1,
        }
        self.assertEqual(
            ab.direction_confirmee_marche_live("BTC", dirs, 1, ctx, "SWING"),
            1,
        )
        ctx["tv_indicator_mtf"]["snapshots"]["H1"]["direction"] = -1
        self.assertEqual(
            ab.direction_confirmee_marche_live("BTC", dirs, 1, ctx, "SWING"),
            0,
        )
        ctx["tv_indicator_mtf"]["snapshots"]["H1"]["direction"] = 1
        ctx["tv_indicator_mtf"]["snapshots"]["H4"]["direction"] = -1
        self.assertEqual(
            ab.direction_confirmee_marche_live("BTC", dirs, 1, ctx, "SWING"),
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
