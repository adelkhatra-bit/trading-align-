from __future__ import annotations

import asyncio
import json
from pathlib import Path
import sys
import types
import unittest
from unittest import mock

# The production worker installs websockets; the unit tests only exercise pure
# detector logic and must not require a live network dependency.
sys.modules.setdefault("websockets", types.SimpleNamespace(connect=None))

import align_fast_detector as detector


def bridge_payload(*, ok=True, fresh=True, triggered=True, confirmed=True, active_feed_fresh=True, rr_levels=(95.0, 110.0),
                   direction="LONG", zone=(99.0, 101.0), robot_age_ms=1000, mtf_directions=None, mtf_fresh=None,
                   active_timeframe="M1", tv_price=100.0):
    sl, tp1 = rr_levels
    robot = {
        "signal": direction,
        "entry": 100.0,
        "sl": sl,
        "tp1": tp1,
        "tp2": tp1 + 5.0 if direction == "LONG" else tp1 - 5.0,
        "entryZoneLow": zone[0],
        "entryZoneHigh": zone[1],
        "entryTriggered": triggered,
        "planTimeframe": "M15",
        "strategy": "SCALPING",
        "entryTimeframe": "M1",
        "confirmed": confirmed,
        "entryDecision": zone[0] + (zone[1] - zone[0]) * (0.25 if direction == "LONG" else 0.75),
        "entryBarTime": 1_700_000_000_000,
        "entryBarOpen": zone[0] + (zone[1] - zone[0]) * (0.25 if direction == "LONG" else 0.75),
        "entryBarHigh": max(101.0, zone[1] + 1.0),
        "entryBarLow": min(98.0, zone[0] - 1.0),
        "entryBarClose": 100.0,
        "anticipation": "AUCUNE",
        "rsi_etat": "NORMAL",
        "volume_etat": "OK",
        "rsi_1m": 54.0,
        "rsi_5m": 52.0,
        "rsi_15m": 51.0,
        "macro_bull": 4,
        "macro_bear": 3,
    }
    direction_value = 1 if direction == "LONG" else -1
    mtf_directions = mtf_directions or {"M1": direction_value, "M3": direction_value, "M5": direction_value}
    mtf_fresh = mtf_fresh or {"M1": True, "M3": True, "M5": True}
    return {
        "symbol": "BTCUSD",
        "ok": ok,
        "canonicalPlanFresh": fresh,
        "activeTimeframe": active_timeframe,
        "activeTimeframeFresh": active_feed_fresh,
        "snapshots": {
            "M1": {"fresh": mtf_fresh["M1"], "price": tv_price, "direction": mtf_directions["M1"], "rsi": 54.0},
            "M3": {"fresh": mtf_fresh["M3"], "price": tv_price, "direction": mtf_directions["M3"], "rsi": 53.0},
            "M5": {"fresh": mtf_fresh["M5"], "price": tv_price, "direction": mtf_directions["M5"], "rsi": 52.0},
            "M15": {
                "fresh": fresh,
                "confirmed": confirmed,
                "robotFresh": fresh,
                "robotAgeMs": robot_age_ms,
                "robotV12": robot,
                "direction": 1 if direction == "LONG" else -1,
                "rsi": 51.0,
            },
            "H1": {"fresh": True, "direction": direction_value},
            "H4": {"fresh": True, "direction": direction_value},
        },
    }


class FastDetectorSafetyTests(unittest.TestCase):
    def fetch(self, payload):
        response = mock.MagicMock()
        response.__enter__.return_value.read.return_value = json.dumps(payload).encode()
        with mock.patch.object(detector, "ALIGN_TV_API_URL", "https://bridge.invalid"), \
             mock.patch.object(detector, "ALIGN_TV_READ_TOKEN", "test-token"), \
             mock.patch.object(detector.urllib.request, "urlopen", return_value=response):
            return detector._fetch_plan("BTCUSD")

    def test_reads_explicit_pine_preview_from_wait_without_promoting_it_to_entry(self):
        payload = bridge_payload(confirmed=False, triggered=False)
        robot = payload["snapshots"]["M15"]["robotV12"]
        robot.update({
            "signal": "WAIT",
            "confirmed": False,
            "entryTriggered": False,
            "candidatePlan": {
                "direction": "LONG", "score": 65,
                "entry": 100.0, "sl": 95.0, "tp1": 110.0, "tp2": 115.0,
                "entryZoneLow": 99.0, "entryZoneHigh": 101.0, "entryDecision": 100.0,
                "planTimeframe": "M15", "strategy": "SCALPING", "entryTimeframe": "M1",
                "confirmed": False, "entryTriggered": False,
            },
        })
        payload["snapshots"]["M15"]["confirmed"] = False
        plan = self.fetch(payload)

        self.assertTrue(plan.fresh_now)
        self.assertTrue(plan.candidate_only)
        self.assertEqual(plan.candidate_score, 65)
        self.assertEqual(plan.direction, "LONG")
        self.assertTrue(plan.has_levels)
        self.assertFalse(plan.confirmed)
        self.assertFalse(plan.entry_triggered)

    def test_wait_plan_preserves_exact_pine_verdict_and_scores_for_diagnostics(self):
        payload = bridge_payload(confirmed=False, triggered=False)
        robot = payload["snapshots"]["M15"]["robotV12"]
        robot.update({
            "signal": "WAIT",
            "verdict": "AUCUNE ENTRÉE : configuration insuffisante",
            "confirmed": False,
            "entryTriggered": False,
            "strategy": "DAY",
            "entryTimeframe": "M5",
            "long_score": 68,
            "short_score": 0,
        })
        payload["snapshots"]["M15"]["confirmed"] = False
        plan = self.fetch(payload)

        self.assertEqual(plan.source_signal, "WAIT")
        self.assertEqual(plan.pine_verdict, "AUCUNE ENTRÉE : configuration insuffisante")
        self.assertEqual(plan.long_score, 68)
        self.assertEqual(plan.short_score, 0)
        self.assertFalse(plan.candidate_only)
        self.assertTrue(plan.bridge_snapshot_fresh)
        self.assertFalse(plan.fresh)  # source fraîche, mais aucun plan géométriquement exploitable
        self.assertTrue(plan.strategy_valid)
        self.assertFalse(plan.geometry_valid)
        self.assertFalse(plan.confirmed)
        self.assertFalse(plan.entry_triggered)
        self.assertFalse(plan.has_levels)

    def test_bridge_poll_logs_pine_wait_reason_without_authorizing_signal(self):
        async def run():
            wait_plan = detector.Plan(
                symbol="BTCUSD",
                fresh=False,
                source_signal="WAIT",
                pine_verdict="AUCUNE ENTRÉE : configuration insuffisante",
                strategy="DAY",
                entry_timeframe="M5",
                long_score=68,
                short_score=None,
                bridge_snapshot_fresh=True,
                strategy_valid=True,
                geometry_valid=False,
            )
            state = detector.MarketState(symbol="BTCUSD", label="BTC")
            with mock.patch.object(detector, "_fetch_plan", return_value=wait_plan), \
                 mock.patch.object(detector.log, "info") as logged, \
                 mock.patch.object(detector.asyncio, "sleep", side_effect=asyncio.CancelledError):
                with self.assertRaises(asyncio.CancelledError):
                    await detector._poll_bridge_loop({"BTCUSD": state})

            records = [
                call for call in logged.call_args_list
                if call.args and "plan M15" in str(call.args[0])
            ]
            self.assertEqual(len(records), 1)
            message = records[0].args[0] % records[0].args[1:]
            self.assertIn("PINE WAIT • aucun plan candidat exploitable", message)
            self.assertIn("snapshot_frais=True stratégie_ok=True géométrie_ok=False", message)
            self.assertIn("Pine=WAIT", message)
            self.assertIn("scores=L68/S—", message)
            self.assertIn("confirmé=False", message)
            self.assertIn("verdict=AUCUNE ENTRÉE : configuration insuffisante", message)
            self.assertFalse(state.plan.confirmed)
            self.assertFalse(state.plan.entry_triggered)

        asyncio.run(run())

    def test_bridge_poll_labels_a_stale_snapshot_separately_from_a_fresh_wait(self):
        async def run():
            stale_plan = detector.Plan(
                symbol="BTCUSD",
                fresh=False,
                source_signal="WAIT",
                pine_verdict="AUCUNE ENTRÉE",
                bridge_snapshot_fresh=False,
            )
            state = detector.MarketState(symbol="BTCUSD", label="BTC")
            with mock.patch.object(detector, "_fetch_plan", return_value=stale_plan), \
                 mock.patch.object(detector.log, "info") as logged, \
                 mock.patch.object(detector.asyncio, "sleep", side_effect=asyncio.CancelledError):
                with self.assertRaises(asyncio.CancelledError):
                    await detector._poll_bridge_loop({"BTCUSD": state})

            records = [
                call for call in logged.call_args_list
                if call.args and "plan M15" in str(call.args[0])
            ]
            self.assertEqual(len(records), 1)
            message = records[0].args[0] % records[0].args[1:]
            self.assertIn("BRIDGE M15 PÉRIMÉ / INDISPONIBLE", message)
            self.assertIn("snapshot_frais=False", message)
            self.assertNotIn("PINE WAIT • aucun plan candidat exploitable", message)

        asyncio.run(run())

    def test_verdict_or_score_change_does_not_reset_three_second_zone_hold(self):
        async def run():
            now = detector.time.time()
            shared = {
                "symbol": "BTCUSD",
                "fresh": True,
                "entry": 100.0,
                "sl": 95.0,
                "tp1": 110.0,
                "tp2": 115.0,
                "entry_low": 99.0,
                "entry_high": 101.0,
                "direction": "LONG",
                "confirmed": True,
                "entry_triggered": False,
                "price_on_decision_side": True,
                "strategy": "DAY",
                "entry_timeframe": "M5",
                "active_timeframe": "M3",
                "active_feed_fresh": False,
                "bridge_snapshot_fresh": True,
                "strategy_valid": True,
                "geometry_valid": True,
                "source_signal": "LONG",
                "long_score": 78,
                "short_score": 0,
                "fetched_at": now,
            }
            old_plan = detector.Plan(**shared, pine_verdict="PLAN VALIDÉ : attendre le déclencheur")
            new_plan = detector.Plan(**{
                **shared,
                "long_score": 79,
            }, pine_verdict="PLAN VALIDÉ : confirmation toujours requise")
            state = detector.MarketState(symbol="BTCUSD", label="BTC")
            state.plan = old_plan
            state.in_zone_since = now - 2.5
            initial_since = state.in_zone_since

            with (
                mock.patch.object(detector, "_fetch_plan", return_value=new_plan),
                mock.patch.object(detector.log, "info"),
                mock.patch.object(detector.asyncio, "sleep", side_effect=asyncio.CancelledError),
            ):
                with self.assertRaises(asyncio.CancelledError):
                    await detector._poll_bridge_loop({"BTCUSD": state})

            self.assertEqual(state.plan.pine_verdict, "PLAN VALIDÉ : confirmation toujours requise")
            self.assertEqual(state.in_zone_since, initial_since)

        asyncio.run(run())

    def test_candidate_zone_contact_emits_setup_watch_but_never_entry_ready(self):
        payload = bridge_payload(confirmed=False, triggered=False)
        robot = payload["snapshots"]["M15"]["robotV12"]
        robot.update({
            "signal": "WAIT", "confirmed": False, "entryTriggered": False,
            "candidatePlan": {
                "direction": "LONG", "score": 65,
                "entry": 100.0, "sl": 95.0, "tp1": 110.0, "tp2": 115.0,
                "entryZoneLow": 99.0, "entryZoneHigh": 101.0, "entryDecision": 100.0,
                "planTimeframe": "M15", "strategy": "SCALPING", "entryTimeframe": "M1",
                "confirmed": False, "entryTriggered": False,
            },
        })
        payload["snapshots"]["M15"]["confirmed"] = False
        plan = self.fetch(payload)
        state = detector.MarketState(symbol="BTCUSD", label="BTC")
        state.plan = plan
        with mock.patch.object(detector, "_emit") as emit:
            detector._evaluate(state, 100.0)
        states = [call.args[1] for call in emit.call_args_list]
        self.assertEqual(states, ["SETUP"])
        self.assertNotIn("ENTRY_READY", states)
        self.assertNotIn("MTF_TOUCH", states)

    def test_candidate_plan_near_zone_can_emit_prealert_without_actionable_levels(self):
        payload = bridge_payload(confirmed=False, triggered=False, tv_price=100.5)
        robot = payload["snapshots"]["M15"]["robotV12"]
        robot.update({
            "signal": "WAIT", "confirmed": False, "entryTriggered": False,
            "candidatePlan": {
                "direction": "LONG", "score": 65,
                "entry": 100.0, "sl": 95.0, "tp1": 110.0, "tp2": 115.0,
                "entryZoneLow": 99.9, "entryZoneHigh": 100.1, "entryDecision": 100.0,
                "planTimeframe": "M15", "strategy": "SCALPING", "entryTimeframe": "M1",
                "confirmed": False, "entryTriggered": False,
            },
        })
        payload["snapshots"]["M15"]["confirmed"] = False
        plan = self.fetch(payload)
        state = detector.MarketState(symbol="BTCUSD", label="BTC")
        state.plan = plan
        with mock.patch.object(detector, "_emit") as emit:
            detector._evaluate(state, 100.5)
        states = [call.args[1] for call in emit.call_args_list]
        self.assertIn("PREALERTE", states)
        self.assertNotIn("ENTRY_READY", states)

    def test_indicator_watch_emits_with_valid_plan_before_price_reaches_entry_zone(self):
        payload = bridge_payload(fresh=True, confirmed=True, triggered=False, tv_price=110.0)
        plan = self.fetch(payload)
        self.assertTrue(plan.has_levels)
        self.assertTrue(plan.bridge_snapshot_fresh)
        state = detector.MarketState(symbol="BTCUSD", label="BTC", feed_source="Bybit BTCUSDT")
        state.plan = plan
        events = []
        state.on_event = events.append

        with mock.patch.object(detector, "_emit") as emit:
            detector._evaluate(state, 110.0)

        self.assertEqual(len(events), 1)
        self.assertEqual(events[0]["state"], "INDICATOR_WATCH")
        self.assertEqual(events[0]["indicator_direction"], "HAUSSIER")
        self.assertEqual(events[0]["price"], 110.0)
        emit.assert_not_called()  # le prix est encore hors de la zone et de la préalerte de setup

    def test_indicator_watch_reports_exact_stale_timeframe_blocker(self):
        payload = bridge_payload(
            fresh=True, confirmed=False, triggered=False,
            mtf_fresh={"M1": True, "M3": False, "M5": True},
        )
        plan = self.fetch(payload)
        state = detector.MarketState(symbol="BTCUSD", label="BTC")
        state.plan = plan
        with mock.patch.object(detector.log, "info") as info:
            emitted = detector._evaluate_indicator_watch(state, 100.0)
        self.assertFalse(emitted)
        self.assertTrue(any("M3_CANDLE_STALE" in str(call.args) for call in info.call_args_list))
        self.assertEqual(state.current_state, "IDLE")

    def test_indicator_watch_reports_mtf_non_confluence_reason(self):
        payload = bridge_payload(
            fresh=True, confirmed=False, triggered=False,
            mtf_directions={"M1": 1, "M3": -1, "M5": 1},
        )
        plan = self.fetch(payload)
        state = detector.MarketState(symbol="BTCUSD", label="BTC")
        state.plan = plan
        with mock.patch.object(detector.log, "info") as info:
            emitted = detector._evaluate_indicator_watch(state, 100.0)
        self.assertFalse(emitted)
        self.assertTrue(any("M1_M3_NOT_ALIGNED_WITH_M15" in str(call.args) for call in info.call_args_list))

    def test_indicator_watch_uses_closed_m1_m3_before_a_trade_plan_exists(self):
        payload = bridge_payload(fresh=True, confirmed=False, triggered=False)
        robot = payload["snapshots"]["M15"]["robotV12"]
        robot.update({
            "signal": "WAIT", "strategy": "", "entryTimeframe": "UNSUPPORTED",
            "entry": None, "sl": None, "tp1": None, "tp2": None,
            "entryZoneLow": None, "entryZoneHigh": None, "entryDecision": None,
            "candidatePlan": None, "confirmed": False, "entryTriggered": False,
        })
        payload["snapshots"]["M15"]["robotV12"] = robot
        payload["snapshots"]["M15"]["direction"] = 1
        payload["snapshots"]["M15"]["confirmed"] = False
        plan = self.fetch(payload)
        self.assertTrue(plan.bridge_snapshot_fresh)
        self.assertFalse(plan.has_levels)
        state = detector.MarketState(symbol="BTCUSD", label="BTC", feed_source="Bybit BTCUSDT")
        state.plan = plan
        events = []
        state.on_event = events.append
        detector._evaluate(state, 100.0)
        self.assertEqual(len(events), 1)
        self.assertEqual(events[0]["state"], "INDICATOR_WATCH")
        self.assertEqual(events[0]["indicator_direction"], "HAUSSIER")
        self.assertEqual(events[0]["m15_direction"], 1)
        self.assertEqual(state.current_state, "INDICATOR_WATCH")
        detector._evaluate(state, 100.0)
        self.assertEqual(len(events), 1, "indicator watch cooldown must prevent repeated Telegram alerts")

    def test_pine_anticipation_emits_reversal_watch_before_m15_confirmation(self):
        payload = bridge_payload(fresh=True, confirmed=False, triggered=False, direction="SHORT",
                                 mtf_directions={"M1": 1, "M3": 1, "M5": -1})
        robot = payload["snapshots"]["M15"]["robotV12"]
        robot.update({
            "signal": "WAIT", "strategy": "", "entryTimeframe": "UNSUPPORTED",
            "entry": None, "sl": None, "tp1": None, "tp2": None,
            "entryZoneLow": None, "entryZoneHigh": None, "entryDecision": None,
            "candidatePlan": None, "confirmed": False, "entryTriggered": False,
            "anticipation": "HAUSSIER",
        })
        payload["snapshots"]["M15"]["robotV12"] = robot
        payload["snapshots"]["M15"]["direction"] = -1
        payload["snapshots"]["M15"]["confirmed"] = False
        plan = self.fetch(payload)
        state = detector.MarketState(symbol="XAUUSD", label="GOLD", feed_source="Bybit XAUUSDT")
        state.plan = plan
        events = []
        state.on_event = events.append
        detector._evaluate(state, 4000.0)
        self.assertEqual(len(events), 1)
        self.assertEqual(events[0]["state"], "REVERSAL_WATCH")
        self.assertEqual(events[0]["indicator_direction"], "HAUSSIER")
        self.assertEqual(events[0]["anticipation"], "HAUSSIER")
        self.assertFalse(plan.has_levels)

    def test_indicator_watch_never_emits_from_stale_micro_snapshots(self):
        payload = bridge_payload(fresh=True, confirmed=False, triggered=False,
                                 mtf_fresh={"M1": True, "M3": False, "M5": True})
        robot = payload["snapshots"]["M15"]["robotV12"]
        robot.update({
            "signal": "WAIT", "strategy": "", "entryTimeframe": "UNSUPPORTED",
            "entry": None, "sl": None, "tp1": None, "tp2": None,
            "entryZoneLow": None, "entryZoneHigh": None, "entryDecision": None,
            "candidatePlan": None, "confirmed": False, "entryTriggered": False,
        })
        payload["snapshots"]["M15"]["robotV12"] = robot
        payload["snapshots"]["M15"]["direction"] = 1
        payload["snapshots"]["M15"]["confirmed"] = False
        plan = self.fetch(payload)
        state = detector.MarketState(symbol="BTCUSD", label="BTC")
        state.plan = plan
        events = []
        state.on_event = events.append
        detector._evaluate(state, 100.0)
        self.assertEqual(events, [])

    def test_reads_canonical_zone_and_signal_not_numeric_m15_direction(self):
        plan = self.fetch(bridge_payload(direction="LONG", zone=(98.5, 100.5)))
        self.assertEqual(plan.direction, "LONG")
        self.assertEqual(plan.zone_low(), 98.5)
        self.assertEqual(plan.zone_high(), 100.5)
        self.assertTrue(plan.has_levels)

    def test_unrelated_mtf_staleness_does_not_block_canonical_m15_plan(self):
        payload = bridge_payload(ok=False, fresh=True)
        plan = self.fetch(payload)
        self.assertTrue(plan.fresh)
        self.assertTrue(plan.has_levels)

    def test_bridge_symbol_mismatch_is_rejected(self):
        payload = bridge_payload()
        payload["symbol"] = "XAUUSD"
        plan = self.fetch(payload)
        self.assertFalse(plan.fresh)
        self.assertFalse(plan.has_levels)

    def test_plan_becomes_stale_after_robot_freshness_window(self):
        plan = self.fetch(bridge_payload(robot_age_ms=151_000))
        self.assertTrue(plan.fresh)  # bridge snapshot flag from the poll moment
        self.assertFalse(plan.fresh_now)  # local clock gate prevents stale cached ENTRY READY

    def test_stale_active_tick_blocks_entry_ready_but_not_early_setup(self):
        plan = self.fetch(bridge_payload(active_feed_fresh=False, triggered=True))
        self.assertTrue(plan.fresh_now)
        self.assertFalse(plan.active_feed_fresh)
        self.assertFalse(plan.entry_triggered)
        state = detector.MarketState(symbol="BTCUSD", label="BTC")
        state.plan = plan
        with mock.patch.object(detector, "_emit") as emit:
            detector._evaluate(state, 100.0)
        self.assertIn("SETUP", [call.args[1] for call in emit.call_args_list])
        self.assertNotIn("ENTRY_READY", [call.args[1] for call in emit.call_args_list])

    def test_entry_trigger_must_be_confirmed_by_bridge(self):
        plan = self.fetch(bridge_payload(triggered=False))
        self.assertTrue(plan.fresh)
        self.assertFalse(plan.entry_triggered)

    def test_plan_age_uses_source_robot_age_not_http_poll_time(self):
        plan = self.fetch(bridge_payload(robot_age_ms=120_000))
        self.assertGreaterEqual(plan.age_s, 119.0)

    def test_short_zone_uses_explicit_pine_bounds_not_stop(self):
        payload = bridge_payload(direction="SHORT", rr_levels=(105.0, 90.0), zone=(99.5, 100.5))
        plan = self.fetch(payload)
        self.assertEqual(plan.direction, "SHORT")
        self.assertEqual(plan.zone_low(), 99.5)
        self.assertEqual(plan.zone_high(), 100.5)

    def test_entry_mtf_confluence_requires_fresh_m1_m3_m5_in_plan_direction(self):
        plan = self.fetch(bridge_payload(direction="LONG"))
        self.assertTrue(plan.entry_mtf_confluence)

        opposite_m3 = self.fetch(bridge_payload(
            direction="LONG", mtf_directions={"M1": 1, "M3": -1, "M5": 1}
        ))
        self.assertFalse(opposite_m3.entry_mtf_confluence)

        stale_m5 = self.fetch(bridge_payload(
            direction="LONG", mtf_fresh={"M1": True, "M3": True, "M5": False}
        ))
        self.assertTrue(stale_m5.entry_mtf_confluence)  # two fresh aligned frames are enough for a watch alert

    def test_two_of_three_aligned_frames_allow_non_actionable_confluence_watch(self):
        two_aligned = self.fetch(bridge_payload(
            direction="LONG",
            mtf_directions={"M1": 1, "M3": 1, "M5": 0},
        ))
        self.assertTrue(two_aligned.entry_mtf_confluence)

        opposing_fresh = self.fetch(bridge_payload(
            direction="LONG",
            mtf_directions={"M1": 1, "M3": 1, "M5": -1},
        ))
        self.assertFalse(opposing_fresh.entry_mtf_confluence)

    def test_touch_before_decision_line_emits_watch_but_never_entry_ready(self):
        payload = bridge_payload(triggered=False, confirmed=True)
        payload["snapshots"]["M1"]["price"] = 99.2
        plan = self.fetch(payload)
        self.assertFalse(plan.price_on_decision_side)
        self.assertTrue(plan.entry_mtf_confluence)

        state = detector.MarketState(symbol="BTCUSD", label="BTC")
        state.plan = plan
        with mock.patch.object(detector, "_emit") as emit:
            detector._evaluate(state, 99.2)
        states = [call.args[1] for call in emit.call_args_list]
        self.assertIn("MTF_TOUCH", states)
        self.assertNotIn("ENTRY_READY", states)

    def test_tradingview_price_is_authoritative_when_external_tick_disagrees(self):
        for timeframe in ("M1", "M3", "M5"):
            with self.subTest(timeframe=timeframe):
                plan = self.fetch(bridge_payload(
                    triggered=False, confirmed=True, active_timeframe=timeframe, tv_price=100.0,
                    mtf_directions={"M1": 1, "M3": -1, "M5": 0},
                ))
                self.assertFalse(plan.entry_mtf_confluence)
                state = detector.MarketState(symbol="BTCUSD", label="BTC")
                state.plan = plan
                with mock.patch.object(detector, "_emit") as emit:
                    detector._evaluate(state, 102.0)  # External tick is outside; TradingView touches.
                touch = next(call for call in emit.call_args_list if call.args[1] == "LINE_TOUCH")
                self.assertEqual(touch.args[2], 100.0)
                self.assertEqual(touch.args[4].active_timeframe, timeframe)

    def test_candidate_and_confirmed_plans_do_not_share_alert_cooldown(self):
        state = detector.MarketState(symbol="BTCUSD", label="BTC")
        state.plan = detector.Plan(
            symbol="BTCUSD", fresh=True, entry=100, sl=95, tp1=110,
            tp2=115, entry_low=99, entry_high=101, direction="LONG",
            candidate_only=True,
        )
        state.record_alert("PREALERTE")
        state.plan = detector.Plan(
            symbol="BTCUSD", fresh=True, entry=100, sl=95, tp1=110,
            tp2=115, entry_low=99, entry_high=101, direction="LONG",
            candidate_only=False,
        )
        self.assertTrue(state.alert_allowed("PREALERTE"))

    def test_line_touch_cooldown_is_separate_for_each_active_timeframe(self):
        state = detector.MarketState(symbol="BTCUSD", label="BTC")
        state.plan = detector.Plan(
            symbol="BTCUSD", fresh=True, entry=100, sl=95, tp1=110,
            entry_low=99, entry_high=101, direction="LONG",
            active_timeframe="M1",
        )
        state.record_alert("LINE_TOUCH")
        state.plan.active_timeframe = "M3"
        self.assertTrue(state.alert_allowed("LINE_TOUCH"))

    def test_external_tick_cannot_fake_touch_when_tradingview_is_outside_zone(self):
        plan = self.fetch(bridge_payload(tv_price=102.0))
        state = detector.MarketState(symbol="BTCUSD", label="BTC")
        state.plan = plan
        with mock.patch.object(detector, "_emit") as emit:
            detector._evaluate(state, 100.0)  # External tick touches; TradingView does not.
        states = [call.args[1] for call in emit.call_args_list]
        self.assertNotIn("LINE_TOUCH", states)
        self.assertNotIn("MTF_TOUCH", states)

    def test_stale_tradingview_feed_never_emits_confirmed_line_touch(self):
        plan = self.fetch(bridge_payload(active_feed_fresh=False, tv_price=100.0))
        state = detector.MarketState(symbol="BTCUSD", label="BTC")
        state.plan = plan
        with mock.patch.object(detector, "_emit") as emit:
            detector._evaluate(state, 100.0)
        states = [call.args[1] for call in emit.call_args_list]
        self.assertNotIn("LINE_TOUCH", states)
        self.assertNotIn("ENTRY_READY", states)

    def test_line_touch_is_wired_into_telegram_market_router(self):
        source = Path(__file__).with_name("align_bot.py").read_text(encoding="utf-8")
        start = source.index("def _evenement_fast_vers_telegram")
        end = source.index("def ajouter_evenements_fast", start)
        route = source[start:end]
        self.assertIn('"LINE_TOUCH"', route)
        self.assertIn('elif state == "LINE_TOUCH":', route)
        self.assertIn("Contact TradingView confirmé", route)

    def test_touch_with_m1_m3_m5_confluence_emits_watch_without_authorizing_entry(self):
        plan = self.fetch(bridge_payload(triggered=False, confirmed=True))
        self.assertTrue(plan.fresh_now)
        self.assertTrue(plan.confirmed)
        self.assertTrue(plan.entry_mtf_confluence)
        self.assertTrue(plan.price_on_decision_side)
        self.assertFalse(plan.entry_triggered)

        state = detector.MarketState(symbol="BTCUSD", label="BTC")
        state.plan = plan
        with mock.patch.object(detector, "_emit") as emit:
            detector._evaluate(state, 100.0)
        states = [call.args[1] for call in emit.call_args_list]
        self.assertIn("MTF_TOUCH", states)
        self.assertNotIn("ENTRY_READY", states)

    def test_zone_touch_without_m1_m3_m5_confluence_emits_line_touch_only(self):
        plan = self.fetch(bridge_payload(
            triggered=False, confirmed=True,
            mtf_directions={"M1": 1, "M3": -1, "M5": 1}
        ))
        state = detector.MarketState(symbol="BTCUSD", label="BTC")
        state.plan = plan
        with mock.patch.object(detector, "_emit") as emit:
            detector._evaluate(state, 100.0)
        states = [call.args[1] for call in emit.call_args_list]
        self.assertIn("LINE_TOUCH", states)
        self.assertNotIn("MTF_TOUCH", states)
        self.assertNotIn("ENTRY_READY", states)

    def test_entry_ready_requires_trigger_and_minimum_rr(self):
        state = detector.MarketState(symbol="BTCUSD", label="BTC")
        state.plan = detector.Plan(
            symbol="BTCUSD", fresh=True, entry=100, sl=95, tp1=110,
            tp2=115, entry_low=99, entry_high=101, direction="LONG", confirmed=True, price_on_decision_side=True,
            entry_triggered=False, active_feed_fresh=True,
        )
        state.in_zone_since = detector.time.time() - detector.CONFIRM_DELAY_S - 1
        with mock.patch.object(detector, "_emit") as emit:
            detector._evaluate(state, 100)
        self.assertNotIn("ENTRY_READY", [call.args[1] for call in emit.call_args_list])

        state.plan.entry_triggered = True
        state.in_zone_since = detector.time.time() - detector.CONFIRM_DELAY_S - 1
        with mock.patch.object(detector, "_emit") as emit:
            detector._evaluate(state, 100)
        self.assertIn("ENTRY_READY", [call.args[1] for call in emit.call_args_list])

    def test_entry_ready_rejects_rr_below_minimum(self):
        state = detector.MarketState(symbol="BTCUSD", label="BTC")
        state.plan = detector.Plan(
            symbol="BTCUSD", fresh=True, entry=100, sl=95, tp1=106,
            tp2=108, entry_low=99, entry_high=101, direction="LONG", confirmed=True, price_on_decision_side=True,
            entry_triggered=True, active_feed_fresh=True,
        )
        state.in_zone_since = detector.time.time() - detector.CONFIRM_DELAY_S - 1
        with mock.patch.object(detector, "_emit") as emit:
            detector._evaluate(state, 100)
        self.assertNotIn("ENTRY_READY", [call.args[1] for call in emit.call_args_list])

    def test_state_transition_does_not_bypass_per_state_cooldown(self):
        state = detector.MarketState(symbol="BTCUSD", label="BTC", current_state="PREALERTE")
        state.plan = detector.Plan(
            symbol="BTCUSD", fresh=True, entry=100, sl=95, tp1=110,
            tp2=115, entry_low=99, entry_high=101, direction="LONG", confirmed=True, price_on_decision_side=True,
            entry_triggered=False,
        )
        state.last_alert_at["SETUP"] = detector.time.time()
        with mock.patch.object(detector, "_emit") as emit:
            detector._evaluate(state, 101.2)
        emit.assert_not_called()

    def test_fresh_plan_transition_restarts_three_second_confirmation(self):
        async def run():
            state = detector.MarketState(symbol="BTCUSD", label="BTC")
            state.plan = detector.Plan(symbol="BTCUSD", fresh=False)
            state.in_zone_since = detector.time.time() - 10
            fresh_plan = detector.Plan(
                symbol="BTCUSD", fresh=True, entry=100, sl=95, tp1=110,
                tp2=115, entry_low=99, entry_high=101, direction="LONG", confirmed=True, price_on_decision_side=True,
                entry_triggered=True, fetched_at=detector.time.time(),
            )
            with mock.patch.object(detector, "_fetch_plan", return_value=fresh_plan), \
                 mock.patch.object(detector.asyncio, "sleep", side_effect=asyncio.CancelledError):
                with self.assertRaises(asyncio.CancelledError):
                    await detector._poll_bridge_loop({"BTCUSD": state})
            self.assertIsNone(state.in_zone_since)
        asyncio.run(run())

    def test_bridge_poll_evaluates_fresh_tv_quote_without_websocket_tick(self):
        async def run():
            now = detector.time.time()
            events = []
            plan = detector.Plan(
                symbol="BTCUSD", fresh=True, entry=100, sl=95, tp1=110,
                tp2=115, entry_low=99, entry_high=101, direction="LONG",
                confirmed=True, entry_triggered=True, price_on_decision_side=True,
                active_feed_fresh=True, tv_price=100.0, fetched_at=now,
            )
            state = detector.MarketState(symbol="BTCUSD", label="BTC", on_event=events.append)
            state.plan = plan
            state.in_zone_since = now - detector.CONFIRM_DELAY_S - 1
            with mock.patch.object(detector, "_fetch_plan", return_value=plan), \
                 mock.patch.object(detector.asyncio, "sleep", side_effect=asyncio.CancelledError):
                with self.assertRaises(asyncio.CancelledError):
                    await detector._poll_bridge_loop({"BTCUSD": state})
            self.assertEqual([event["state"] for event in events], ["ENTRY_READY"])
        asyncio.run(run())

    def test_bridge_poll_exception_discards_cached_plan(self):
        async def run():
            state = detector.MarketState(symbol="BTCUSD", label="BTC")
            state.plan = detector.Plan(
                symbol="BTCUSD", fresh=True, entry=100, sl=95, tp1=110,
                tp2=115, entry_low=99, entry_high=101, direction="LONG", confirmed=True, price_on_decision_side=True,
                entry_triggered=True,
            )
            with mock.patch.object(detector, "_fetch_plan", side_effect=ValueError("bad payload")), \
                 mock.patch.object(detector.asyncio, "sleep", side_effect=asyncio.CancelledError):
                with self.assertRaises(asyncio.CancelledError):
                    await detector._poll_bridge_loop({"BTCUSD": state})
            self.assertIsNotNone(state.plan)
            self.assertFalse(state.plan.fresh)
            self.assertFalse(state.plan.has_levels)
        asyncio.run(run())

    def test_master_flag_stops_detector_and_blocks_telegram(self):
        async def run():
            with mock.patch.object(detector, "FAST_LAYER_ENABLED", False):
                await detector._main()
        asyncio.run(run())
        with mock.patch.object(detector, "FAST_LAYER_ENABLED", False), \
             mock.patch.object(detector, "FAST_LAYER_TELEGRAM_ENABLED", True), \
             mock.patch.object(detector.urllib.request, "urlopen") as urlopen:
            detector._send_telegram("test")
        urlopen.assert_not_called()

    def test_gold_uses_bybit_linear_market_not_spot(self):
        import inspect
        source = inspect.getsource(detector._bybit_gold)
        self.assertIn("wss://stream.bybit.com/v5/public/linear", source)
        self.assertNotIn("wss://stream.bybit.com/v5/public/spot", source)

    def test_btc_uses_bybit_linear_market_not_binance_restricted_feed(self):
        import inspect
        source = inspect.getsource(detector._bybit_btc)
        self.assertIn("wss://stream.bybit.com/v5/public/linear", source)
        self.assertIn("publicTrade.BTCUSDT", source)
        self.assertNotIn("stream.binance.com", source)


    def test_telegram_exception_logs_never_include_token(self):
        token = "SECRET_TEST_TOKEN_DO_NOT_LOG"
        with mock.patch.object(detector, "FAST_LAYER_ENABLED", True), \
             mock.patch.object(detector, "FAST_LAYER_TELEGRAM_ENABLED", True), \
             mock.patch.object(detector, "TELEGRAM_BOT_TOKEN", token), \
             mock.patch.object(detector, "TELEGRAM_CHAT_ID", "123"), \
             mock.patch.object(detector.urllib.request, "urlopen", side_effect=RuntimeError("failed " + token)), \
             mock.patch.object(detector.log, "warning") as warning:
            detector._send_telegram("test")
        self.assertNotIn(token, str(warning.call_args))

    def test_optional_websocket_dependency_is_declared(self):
        from pathlib import Path
        requirements = Path(__file__).with_name("requirements-fast-detector.txt").read_text(encoding="utf-8")
        self.assertIn("websockets>=", requirements)

    def test_live_smoke_workflow_is_main_only_and_telegram_disabled(self):
        from pathlib import Path
        workflow = (Path(__file__).parents[1] / ".github" / "workflows" / "align-fast-detector-smoke.yml").read_text(encoding="utf-8")
        self.assertIn("workflow_dispatch:", workflow)
        self.assertIn("if: github.ref == 'refs/heads/main'", workflow)
        self.assertIn('FAST_LAYER_ENABLED: "1"', workflow)
        self.assertIn('FAST_LAYER_TELEGRAM_ENABLED: "0"', workflow)
        self.assertNotIn("TELEGRAM_BOT_TOKEN", workflow)
        self.assertNotIn("sendMessage", workflow)
        self.assertIn("timeout --signal=INT", workflow)

    def test_non_finite_numbers_are_rejected(self):
        self.assertIsNone(detector._float(float("nan")))
        self.assertIsNone(detector._float(float("inf")))


    def test_fresh_confirmed_plan_is_not_required_for_prealert_or_setup(self):
        plan = self.fetch(bridge_payload(confirmed=False, triggered=True))
        self.assertTrue(plan.fresh_now)
        self.assertTrue(plan.has_levels)
        self.assertFalse(plan.confirmed)
        self.assertFalse(plan.entry_triggered)

        state = detector.MarketState(symbol="BTCUSD", label="BTC")
        state.plan = plan
        with mock.patch.object(detector, "_emit") as emit:
            detector._evaluate(state, 100.0)
        self.assertIn("SETUP", [call.args[1] for call in emit.call_args_list])
        self.assertNotIn("ENTRY_READY", [call.args[1] for call in emit.call_args_list])

    def test_prealert_and_setup_thresholds_scale_to_the_actual_pine_zone(self):
        state = detector.MarketState(symbol="BTCUSD", label="BTC")
        state.plan = detector.Plan(
            symbol="BTCUSD", fresh=True, entry=100, sl=95, tp1=110,
            tp2=115, entry_low=99.9, entry_high=100.1, direction="LONG", confirmed=True, price_on_decision_side=True,
        )
        with mock.patch.object(detector, "_emit") as emit:
            detector._evaluate(state, 100.5)
        self.assertIn("PREALERTE", [call.args[1] for call in emit.call_args_list])

        state.current_state = "IDLE"
        state.last_alert_at.clear()
        with mock.patch.object(detector, "_emit") as emit:
            detector._evaluate(state, 100.2)
        self.assertIn("SETUP", [call.args[1] for call in emit.call_args_list])

    def test_stale_plan_never_emits_approach_alert_outside_zone(self):
        state = detector.MarketState(symbol="BTCUSD", label="BTC")
        state.plan = detector.Plan(
            symbol="BTCUSD", fresh=False, entry=100, sl=95, tp1=110,
            tp2=115, entry_low=99, entry_high=101, direction="LONG",
            confirmed=True,
        )
        with mock.patch.object(detector, "_emit") as emit:
            detector._evaluate(state, 101.5)
        emit.assert_not_called()
        self.assertEqual(state.current_state, "IDLE")

    def test_stale_zone_notice_never_exposes_old_entry_or_stop(self):
        events = []
        state = detector.MarketState(symbol="BTCUSD", label="BTC", on_event=events.append)
        state.plan = detector.Plan(
            symbol="BTCUSD", fresh=False, entry=100, sl=95, tp1=110,
            tp2=115, entry_low=99, entry_high=101, direction="LONG",
            confirmed=True,
        )
        with mock.patch.object(detector, "_send_telegram") as direct_send:
            detector._evaluate(state, 100)
        direct_send.assert_not_called()
        self.assertEqual(len(events), 1)
        self.assertEqual(events[0]["state"], "SETUP_PLAN_STALE")
        self.assertNotIn("Entry :", events[0]["message"])
        self.assertNotIn("SL :", events[0]["message"])

    def test_fast_event_callback_replaces_direct_telegram_delivery(self):
        events = []
        state = detector.MarketState(symbol="BTCUSD", label="BTC", on_event=events.append)
        state.plan = detector.Plan(
            symbol="BTCUSD", fresh=True, entry=100, sl=95, tp1=110,
            tp2=115, entry_low=99.9, entry_high=100.1, direction="LONG",
            confirmed=True,
        )
        with mock.patch.object(detector, "_send_telegram") as direct_send:
            detector._evaluate(state, 100.5)
        direct_send.assert_not_called()
        self.assertEqual(events[0]["market"], "BTC")
        self.assertEqual(events[0]["state"], "PREALERTE")


    def test_entry_ready_is_not_repeated_for_the_same_plan(self):
        state = detector.MarketState(symbol="BTCUSD", label="BTC")
        state.plan = detector.Plan(
            symbol="BTCUSD", fresh=True, entry=100, sl=95, tp1=110,
            tp2=115, entry_low=99, entry_high=101, direction="LONG",
            entry_triggered=True, confirmed=True, price_on_decision_side=True, active_feed_fresh=True,
        )
        state.in_zone_since = detector.time.time() - detector.CONFIRM_DELAY_S - 1
        with mock.patch.object(detector, "_emit") as emit:
            detector._evaluate(state, 100)
        self.assertEqual([call.args[1] for call in emit.call_args_list], ["ENTRY_READY"])

        state.in_zone_since = detector.time.time() - detector.CONFIRM_DELAY_S - 1
        with mock.patch.object(detector, "_emit") as emit:
            detector._evaluate(state, 100)
        emit.assert_not_called()


    def test_entry_ready_requires_bridge_confirmation_and_decision_side(self):
        state = detector.MarketState(symbol="BTCUSD", label="BTC")
        state.plan = detector.Plan(
            symbol="BTCUSD", fresh=True, entry=100, sl=95, tp1=110,
            tp2=115, entry_low=99, entry_high=101, direction="LONG",
            entry_triggered=True, confirmed=True, price_on_decision_side=False, active_feed_fresh=True,
        )
        state.in_zone_since = detector.time.time() - detector.CONFIRM_DELAY_S - 1
        with mock.patch.object(detector, "_emit") as emit:
            detector._evaluate(state, 100)
        self.assertNotIn("ENTRY_READY", [call.args[1] for call in emit.call_args_list])


    def test_fast_entry_rr_threshold_matches_main_bot_two_to_one(self):
        below_minimum = detector.Plan(
            symbol="BTCUSD", fresh=True, entry=100, sl=95, tp1=107.5,
            direction="LONG",
        )
        self.assertEqual(below_minimum.risk_reward, 1.5)
        self.assertFalse(below_minimum.rr_valid)

        at_minimum = detector.Plan(
            symbol="BTCUSD", fresh=True, entry=100, sl=95, tp1=110,
            direction="LONG",
        )
        self.assertEqual(at_minimum.risk_reward, 2.0)
        self.assertTrue(at_minimum.rr_valid)

    def test_touch_messages_use_real_line_breaks(self):
        for alert_state in ("MTF_TOUCH", "LINE_TOUCH"):
            with self.subTest(alert_state=alert_state):
                events = []
                state = detector.MarketState(
                    symbol="BTCUSD", label="BTC", on_event=events.append
                )
                plan = detector.Plan(
                    symbol="BTCUSD", fresh=True, entry=100, sl=95, tp1=110,
                    entry_low=99, entry_high=101, direction="LONG",
                    active_timeframe="M1", tv_price=100, active_feed_fresh=True,
                )
                detector._emit(state, alert_state, 100, 0.0, plan)
                self.assertEqual(len(events), 1)
                self.assertIn("\n💵 Prix", events[0]["message"])
                self.assertNotIn("\\n", events[0]["message"])


    def test_scalp_pullback_requires_fresh_m1_and_m3_against_confirmed_m15(self):
        plan = self.fetch(bridge_payload(
            triggered=False, confirmed=True,
            mtf_directions={"M1": -1, "M3": -1, "M5": 1},
        ))
        self.assertTrue(plan.retracement_pullback)
        self.assertFalse(plan.retracement_resume_confirmed)

        one_frame_only = self.fetch(bridge_payload(
            triggered=False, confirmed=True,
            mtf_directions={"M1": -1, "M3": 1, "M5": 1},
        ))
        self.assertFalse(one_frame_only.retracement_pullback)

        stale_m3 = self.fetch(bridge_payload(
            triggered=False, confirmed=True,
            mtf_directions={"M1": -1, "M3": -1, "M5": 1},
            mtf_fresh={"M1": True, "M3": False, "M5": True},
        ))
        self.assertFalse(stale_m3.retracement_pullback)

    def test_scalp_retracement_then_m1_m3_resumption_emits_entry_ready(self):
        pullback = self.fetch(bridge_payload(
            triggered=False, confirmed=True,
            mtf_directions={"M1": -1, "M3": -1, "M5": 1},
        ))
        resume = self.fetch(bridge_payload(
            triggered=False, confirmed=True,
            mtf_directions={"M1": 1, "M3": 1, "M5": 1},
        ))
        self.assertTrue(pullback.fresh_now)
        self.assertTrue(pullback.confirmed)
        self.assertFalse(pullback.entry_triggered)
        self.assertTrue(resume.retracement_resume_confirmed)
        self.assertFalse(resume.entry_triggered)

        events = []
        state = detector.MarketState(symbol="BTCUSD", label="BTC", on_event=events.append)
        state.plan = pullback
        with mock.patch.object(detector, "time") as clock:
            clock.time.return_value = 10_000.0
            detector._evaluate(state, 100.0)
            clock.time.return_value = 10_004.0
            state.plan = resume
            detector._evaluate(state, 100.0)

        self.assertEqual([event["state"] for event in events], ["RETRACEMENT", "ENTRY_READY"])
        self.assertEqual(events[-1]["trigger_source"], "RETRACEMENT_M1_M3")
        self.assertIsNotNone(state.retracement_seen_at)

    def test_scalp_resumption_without_observed_pullback_never_emits_entry_ready(self):
        plan = self.fetch(bridge_payload(
            triggered=False, confirmed=True,
            mtf_directions={"M1": 1, "M3": 1, "M5": 1},
        ))
        self.assertTrue(plan.retracement_resume_confirmed)
        state = detector.MarketState(symbol="BTCUSD", label="BTC")
        state.plan = plan
        state.in_zone_since = detector.time.time() - detector.CONFIRM_DELAY_S - 1
        with mock.patch.object(detector, "_emit") as emit:
            detector._evaluate(state, 100.0)
        states = [call.args[1] for call in emit.call_args_list]
        self.assertNotIn("RETRACEMENT", states)
        self.assertNotIn("ENTRY_READY", states)
        self.assertIsNone(state.retracement_seen_at)

    def test_scalp_resumption_is_blocked_by_fresh_opposing_m5(self):
        pullback = self.fetch(bridge_payload(
            triggered=False, confirmed=True,
            mtf_directions={"M1": -1, "M3": -1, "M5": -1},
        ))
        opposed_resume = self.fetch(bridge_payload(
            triggered=False, confirmed=True,
            mtf_directions={"M1": 1, "M3": 1, "M5": -1},
        ))
        self.assertTrue(pullback.retracement_pullback)
        self.assertFalse(opposed_resume.retracement_resume_confirmed)

        state = detector.MarketState(symbol="BTCUSD", label="BTC")
        state.plan = pullback
        state.retracement_seen_at = detector.time.time()
        state.retracement_plan_key = (
            pullback.symbol, pullback.direction, pullback.entry, pullback.sl,
            pullback.tp1, pullback.tp2, pullback.entry_low, pullback.entry_high,
            pullback.strategy, pullback.entry_timeframe,
        )
        state.in_zone_since = detector.time.time() - detector.CONFIRM_DELAY_S - 1
        state.plan = opposed_resume
        with mock.patch.object(detector, "_emit") as emit:
            detector._evaluate(state, 100.0)
        self.assertNotIn("ENTRY_READY", [call.args[1] for call in emit.call_args_list])

    def test_active_timeframe_change_does_not_reset_m15_zone_hold(self):
        async def run():
            now = detector.time.time()
            fields = {
                "symbol": "BTCUSD", "fresh": True, "entry": 100.0, "sl": 95.0,
                "tp1": 110.0, "tp2": 115.0, "entry_low": 99.0, "entry_high": 101.0,
                "direction": "LONG", "confirmed": True, "entry_triggered": False,
                "price_on_decision_side": True, "strategy": "SCALPING", "entry_timeframe": "M1",
                "active_feed_fresh": True, "tv_price": 100.0, "fetched_at": now,
            }
            old_plan = detector.Plan(**fields, active_timeframe="M1")
            new_plan = detector.Plan(**fields, active_timeframe="M3")
            state = detector.MarketState(
                symbol="BTCUSD", label="BTC", on_event=lambda event: None
            )
            state.plan = old_plan
            state.retracement_plan_key = (
                old_plan.symbol, old_plan.direction, old_plan.entry, old_plan.sl,
                old_plan.tp1, old_plan.tp2, old_plan.entry_low, old_plan.entry_high,
                old_plan.strategy, old_plan.entry_timeframe,
            )
            state.in_zone_since = now - 2.5
            initial_since = state.in_zone_since
            with (
                mock.patch.object(detector, "_fetch_plan", return_value=new_plan),
                mock.patch.object(detector.asyncio, "sleep", side_effect=asyncio.CancelledError),
            ):
                with self.assertRaises(asyncio.CancelledError):
                    await detector._poll_bridge_loop({"BTCUSD": state})
            self.assertEqual(state.in_zone_since, initial_since)

        asyncio.run(run())


    def test_market_activity_alerts_without_any_pine_entry_plan(self):
        state = detector.MarketState(symbol="BTCUSD", label="BTC", feed_source="Bybit BTCUSDT")
        events = []
        state.on_event = events.append
        prices = [
            (1000.0, 100.00), (1002.0, 100.01), (1004.0, 100.00),
            (1007.0, 100.02), (1010.0, 100.01), (1013.0, 100.22),
        ]
        with (
            mock.patch.object(detector, "MARKET_ACTIVITY_MIN_TICKS", 6),
            mock.patch.object(detector, "MARKET_ACTIVITY_MIN_COVERAGE_S", 8.0),
            mock.patch.object(detector, "MARKET_ACTIVITY_COOLDOWN_S", 30.0),
            mock.patch.dict(detector.MARKET_ACTIVITY_THRESHOLDS_PCT, {"BTCUSD": 0.10}),
            mock.patch.dict(detector.MARKET_ACTIVITY_DIRECTION_MIN_PCT, {"BTCUSD": 0.03}),
        ):
            results = [
                detector._record_market_activity(state, price, now=timestamp)
                for timestamp, price in prices
            ]

        self.assertEqual(results, [False, False, False, False, False, True])
        self.assertEqual(len(events), 1)
        event = events[0]
        self.assertEqual(event["state"], "MARKET_ACTIVE")
        self.assertEqual(event["market"], "BTC")
        self.assertIsNone(event["plan"])
        self.assertEqual(event["impulse_direction"], "HAUSSIER")
        self.assertGreaterEqual(event["activity_range_pct"], 0.10)
        self.assertGreaterEqual(event["net_change_pct"], 0.03)
        self.assertEqual(event["feed_source"], "Bybit BTCUSDT")

    def test_market_activity_sens_non_annonce_si_le_mouvement_n_est_pas_a_sens_unique(self):
        """Amplitude 0,136 % mais variation nette -0,054 % (moins de la moitié) : « sens non confirmé », pas « baissier »."""
        def lance(prices):
            state = detector.MarketState(symbol="BTCUSD", label="BTC", feed_source="Bybit BTCUSDT")
            events = []
            state.on_event = events.append
            with (
                mock.patch.object(detector, "MARKET_ACTIVITY_MIN_TICKS", 6),
                mock.patch.object(detector, "MARKET_ACTIVITY_MIN_COVERAGE_S", 8.0),
                mock.patch.object(detector, "MARKET_ACTIVITY_COOLDOWN_S", 0.0),
                mock.patch.dict(detector.MARKET_ACTIVITY_THRESHOLDS_PCT, {"BTCUSD": 0.10}),
                mock.patch.dict(detector.MARKET_ACTIVITY_DIRECTION_MIN_PCT, {"BTCUSD": 0.03}),
            ):
                for timestamp, price in prices:
                    detector._record_market_activity(state, price, now=timestamp)
            return events
        va_et_vient = lance([(1000.0, 100.00), (1002.0, 100.08), (1004.0, 100.03), (1007.0, 99.99), (1010.0, 99.944), (1013.0, 99.946)])
        self.assertEqual(len(va_et_vient), 1)
        self.assertEqual(va_et_vient[0]["impulse_direction"], "INDECIS")
        self.assertLess(va_et_vient[0]["net_change_pct"], -0.03)           # le seuil de sens seul l'aurait annoncé « baissier »
        a_sens_unique = lance([(1000.0, 100.00), (1002.0, 100.02), (1004.0, 100.04), (1007.0, 100.07), (1010.0, 100.10), (1013.0, 100.13)])
        self.assertEqual(a_sens_unique[0]["impulse_direction"], "HAUSSIER")

    def test_market_activity_classifies_a_fast_downward_impulse(self):
        state = detector.MarketState(symbol="XAUUSD", label="GOLD", feed_source="Bybit XAUUSDT")
        events = []
        state.on_event = events.append
        prices = [
            (2000.0, 4000.0), (2002.0, 3999.8), (2004.0, 3999.9),
            (2007.0, 3999.7), (2010.0, 3999.8), (2013.0, 3997.0),
        ]
        with (
            mock.patch.object(detector, "MARKET_ACTIVITY_MIN_TICKS", 6),
            mock.patch.object(detector, "MARKET_ACTIVITY_MIN_COVERAGE_S", 8.0),
            mock.patch.object(detector, "MARKET_ACTIVITY_COOLDOWN_S", 0.0),
            mock.patch.dict(detector.MARKET_ACTIVITY_THRESHOLDS_PCT, {"XAUUSD": 0.06}),
            mock.patch.dict(detector.MARKET_ACTIVITY_DIRECTION_MIN_PCT, {"XAUUSD": 0.015}),
        ):
            for timestamp, price in prices:
                detector._record_market_activity(state, price, now=timestamp)

        self.assertEqual(len(events), 1)
        self.assertEqual(events[0]["impulse_direction"], "BAISSIER")
        self.assertLess(events[0]["net_change_pct"], -0.015)

    def test_market_activity_waits_for_enough_ticks_and_does_not_repeat_one_impulse(self):
        state = detector.MarketState(symbol="BTCUSD", label="BTC")
        events = []
        state.on_event = events.append
        prices = [
            (3000.0, 100.0), (3003.0, 100.0), (3006.0, 100.0),
            (3009.0, 100.0), (3012.0, 100.0), (3015.0, 100.3),
            (3018.0, 100.3), (3021.0, 100.3),
        ]
        with (
            mock.patch.object(detector, "MARKET_ACTIVITY_MIN_TICKS", 6),
            mock.patch.object(detector, "MARKET_ACTIVITY_MIN_COVERAGE_S", 8.0),
            mock.patch.object(detector, "MARKET_ACTIVITY_COOLDOWN_S", 0.0),
            mock.patch.dict(detector.MARKET_ACTIVITY_THRESHOLDS_PCT, {"BTCUSD": 0.10}),
        ):
            for timestamp, price in prices:
                detector._record_market_activity(state, price, now=timestamp)

        self.assertEqual(len(events), 1)
        self.assertTrue(state.market_activity_active)

    def test_market_activity_rearms_after_the_rolling_window_returns_to_calm(self):
        state = detector.MarketState(symbol="BTCUSD", label="BTC")
        events = []
        state.on_event = events.append
        with (
            mock.patch.object(detector, "MARKET_ACTIVITY_MIN_TICKS", 6),
            mock.patch.object(detector, "MARKET_ACTIVITY_MIN_COVERAGE_S", 8.0),
            mock.patch.object(detector, "MARKET_ACTIVITY_COOLDOWN_S", 0.0),
            mock.patch.dict(detector.MARKET_ACTIVITY_THRESHOLDS_PCT, {"BTCUSD": 0.10}),
        ):
            first = [
                (4000.0, 100.0), (4003.0, 100.0), (4006.0, 100.0),
                (4009.0, 100.0), (4012.0, 100.0), (4015.0, 100.3),
            ]
            for timestamp, price in first:
                detector._record_market_activity(state, price, now=timestamp)
            self.assertTrue(state.market_activity_active)

            calm = [
                (4070.0, 100.3), (4073.0, 100.3), (4076.0, 100.3),
                (4079.0, 100.3), (4082.0, 100.3), (4085.0, 100.3),
            ]
            for timestamp, price in calm:
                detector._record_market_activity(state, price, now=timestamp)
            self.assertFalse(state.market_activity_active)

            second = [
                (4090.0, 100.3), (4093.0, 100.3), (4096.0, 100.3),
                (4099.0, 100.3), (4102.0, 100.3), (4105.0, 100.0),
            ]
            for timestamp, price in second:
                detector._record_market_activity(state, price, now=timestamp)

        self.assertEqual(len(events), 2)
        self.assertEqual(events[-1]["impulse_direction"], "BAISSIER")

    def _activity_patches(self, cooldown):
        return (
            mock.patch.object(detector, "MARKET_ACTIVITY_MIN_TICKS", 6),
            mock.patch.object(detector, "MARKET_ACTIVITY_MIN_COVERAGE_S", 8.0),
            mock.patch.object(detector, "MARKET_ACTIVITY_COOLDOWN_S", cooldown),
            mock.patch.dict(detector.MARKET_ACTIVITY_THRESHOLDS_PCT, {"BTCUSD": 0.10}),
            mock.patch.dict(detector.MARKET_ACTIVITY_DIRECTION_MIN_PCT, {"BTCUSD": 0.03}),
        )

    def _first_episode(self, state, start):
        for step, price in enumerate([100.00, 100.00, 100.00, 100.00, 100.00, 100.12]):
            detector._record_market_activity(state, price, now=start + step * 3.0)

    def test_market_activity_announces_a_big_spike_while_the_market_never_calms_down(self):
        # Régression : après une alerte, un marché agité (amplitude 0,07 % par minute : jamais « calme »)
        # gardait le verrou d'épisode et un saut de +0,45 % n'était jamais annoncé.
        state = detector.MarketState(symbol="BTCUSD", label="BTC")
        events = []
        state.on_event = events.append
        p = self._activity_patches(30.0)
        with p[0], p[1], p[2], p[3], p[4]:
            self._first_episode(state, 2000.0)
            self.assertEqual(len(events), 1)
            for step in range(60):                       # 3 minutes d'agitation sous le seuil, au-dessus du réarmement
                detector._record_market_activity(
                    state, 100.00 if step % 2 == 0 else 100.07, now=2018.0 + step * 3.0)
            self.assertTrue(state.market_activity_active)
            self.assertEqual(len(events), 1)
            for step, price in enumerate([100.07, 100.10, 100.20, 100.32, 100.40, 100.45]):
                detector._record_market_activity(state, price, now=2203.0 + step * 4.0)

        self.assertEqual(len(events), 2)
        self.assertEqual(events[-1]["impulse_direction"], "HAUSSIER")
        self.assertGreaterEqual(events[-1]["activity_range_pct"], 0.20)

    def test_market_activity_does_not_flood_moderate_agitation_while_locked(self):
        state = detector.MarketState(symbol="BTCUSD", label="BTC")
        events = []
        state.on_event = events.append
        p = self._activity_patches(30.0)
        with p[0], p[1], p[2], p[3], p[4]:
            self._first_episode(state, 3000.0)
            for step in range(100):                      # 5 minutes à 0,12 % par minute : au-dessus du seuil, sous 2× le seuil
                detector._record_market_activity(
                    state, 100.00 if step % 2 == 0 else 100.12, now=3018.0 + step * 3.0)

        self.assertEqual(len(events), 1)
        self.assertTrue(state.market_activity_active)

    def test_market_activity_escalation_still_respects_the_cooldown(self):
        state = detector.MarketState(symbol="BTCUSD", label="BTC")
        events = []
        state.on_event = events.append
        p = self._activity_patches(60.0)
        with p[0], p[1], p[2], p[3], p[4]:
            self._first_episode(state, 4000.0)           # annoncé à t=4015
            for step, price in enumerate([100.15, 100.25, 100.35, 100.40, 100.40]):
                detector._record_market_activity(state, price, now=4018.0 + step * 3.0)
            self.assertEqual(len(events), 1)             # saut fort, mais cooldown de 60 s non écoulé
            detector._record_market_activity(state, 100.38, now=4076.0)

        self.assertEqual(len(events), 2)                 # le choc est annoncé dès que le cooldown le permet

    def test_market_activity_resets_the_announced_range_after_a_real_calm(self):
        state = detector.MarketState(symbol="BTCUSD", label="BTC")
        events = []
        state.on_event = events.append
        p = self._activity_patches(0.0)
        with p[0], p[1], p[2], p[3], p[4]:
            self._first_episode(state, 5000.0)
            self.assertGreater(state.market_activity_announced_range_pct, 0.0)
            for step in range(8):                        # calme complet : la fenêtre glissante ne bouge plus
                detector._record_market_activity(state, 100.12, now=5080.0 + step * 3.0)

        self.assertFalse(state.market_activity_active)
        self.assertEqual(state.market_activity_announced_range_pct, 0.0)


    def test_h1_h4_consensus_classifies_m15_opposition_as_non_actionable_retracement(self):
        for higher_bias, m15_direction in ((1, -1), (-1, 1)):
            with self.subTest(higher_bias=higher_bias):
                plan_direction = "SHORT" if m15_direction == -1 else "LONG"
                payload = bridge_payload(
                    direction=plan_direction, confirmed=False, triggered=False,
                    mtf_directions={"M1": m15_direction, "M3": m15_direction, "M5": 0},
                )
                robot = payload["snapshots"]["M15"]["robotV12"]
                robot.update({
                    "signal": "WAIT", "strategy": "", "entryTimeframe": "UNSUPPORTED",
                    "entry": None, "sl": None, "tp1": None, "tp2": None,
                    "entryZoneLow": None, "entryZoneHigh": None, "entryDecision": None,
                    "candidatePlan": None, "confirmed": False, "entryTriggered": False,
                })
                payload["snapshots"]["M15"]["robotV12"] = robot
                payload["snapshots"]["M15"]["direction"] = m15_direction
                payload["snapshots"]["M15"]["confirmed"] = False
                payload["snapshots"]["H1"]["direction"] = higher_bias
                payload["snapshots"]["H4"]["direction"] = higher_bias
                plan = self.fetch(payload)

                self.assertTrue(plan.h1_fresh)
                self.assertTrue(plan.h4_fresh)
                self.assertEqual(plan.h1_direction, higher_bias)
                self.assertEqual(plan.h4_direction, higher_bias)
                self.assertFalse(plan.has_levels)

                state = detector.MarketState(symbol="BTCUSD", label="BTC")
                state.plan = plan
                events = []
                state.on_event = events.append
                self.assertTrue(detector._evaluate_indicator_watch(state, 100.0))
                self.assertEqual(len(events), 1)
                self.assertEqual(events[0]["state"], "RETRACEMENT_WATCH")
                self.assertEqual(events[0]["indicator_direction"], "HAUSSIER" if higher_bias == 1 else "BAISSIER")
                self.assertEqual(events[0]["m15_direction"], m15_direction)
                self.assertEqual(events[0]["h1_direction"], higher_bias)
                self.assertEqual(events[0]["h4_direction"], higher_bias)
                self.assertFalse(plan.confirmed)

    def test_stale_h1_or_h4_never_classifies_a_retracement(self):
        payload = bridge_payload(
            direction="SHORT", confirmed=False, triggered=False,
            mtf_directions={"M1": -1, "M3": -1, "M5": 0},
        )
        payload["snapshots"]["M15"]["direction"] = -1
        payload["snapshots"]["H1"]["direction"] = 1
        payload["snapshots"]["H4"]["direction"] = 1
        payload["snapshots"]["H4"]["fresh"] = False
        plan = self.fetch(payload)
        self.assertTrue(plan.h1_fresh)
        self.assertFalse(plan.h4_fresh)
        self.assertIsNone(plan.h4_direction)

        state = detector.MarketState(symbol="BTCUSD", label="BTC")
        state.plan = plan
        events = []
        state.on_event = events.append
        self.assertTrue(detector._evaluate_indicator_watch(state, 100.0))
        self.assertEqual(events[0]["state"], "INDICATOR_WATCH")
        self.assertNotEqual(events[0]["state"], "RETRACEMENT_WATCH")

        mixed = bridge_payload(
            direction="SHORT", confirmed=False, triggered=False,
            mtf_directions={"M1": -1, "M3": -1, "M5": 0},
        )
        mixed["snapshots"]["M15"]["direction"] = -1
        mixed["snapshots"]["H1"]["direction"] = 1
        mixed["snapshots"]["H4"]["direction"] = -1
        mixed_plan = self.fetch(mixed)
        mixed_state = detector.MarketState(symbol="BTCUSD", label="BTC")
        mixed_state.plan = mixed_plan
        mixed_events = []
        mixed_state.on_event = mixed_events.append
        self.assertTrue(detector._evaluate_indicator_watch(mixed_state, 100.0))
        self.assertNotEqual(mixed_events[0]["state"], "RETRACEMENT_WATCH")



if __name__ == "__main__":
    unittest.main()


class GoldAgitationSeuilsTests(unittest.TestCase):
    """Régression (21 déc.) : « ÇA BAISSE FORT » annoncé pour -0,04 % sur 60 s (amplitude 0,06 % = seuil).
    Un mouvement de ce niveau est du bruit sur l'or : il ne doit plus sortir comme impulsion."""

    def test_gold_bruit_de_39_millièmes_ne_declenche_pas_d_impulsion(self):
        state = detector.MarketState(symbol="XAUUSD", label="GOLD", feed_source="Bybit XAUUSDT")
        events = []
        state.on_event = events.append
        prices = [
            (2000.0, 3660.0), (2002.0, 3660.8), (2004.0, 3659.9),
            (2007.0, 3658.8), (2010.0, 3659.6), (2013.0, 3658.6),
        ]
        with (
            mock.patch.object(detector, "MARKET_ACTIVITY_MIN_TICKS", 6),
            mock.patch.object(detector, "MARKET_ACTIVITY_MIN_COVERAGE_S", 8.0),
            mock.patch.object(detector, "MARKET_ACTIVITY_COOLDOWN_S", 0.0),
        ):
            for timestamp, price in prices:
                detector._record_market_activity(state, price, now=timestamp)
        self.assertEqual(events, [])

    def test_gold_seuils_par_defaut_sont_au_dessus_du_bruit_observe(self):
        self.assertGreaterEqual(detector.MARKET_ACTIVITY_THRESHOLDS_PCT["XAUUSD"], 0.12)
        self.assertGreaterEqual(detector.MARKET_ACTIVITY_DIRECTION_MIN_PCT["XAUUSD"], 0.05)


class DetecteurEteintParDefaut(unittest.TestCase):
    """Adel, 25 decembre : « on n'utilise plus Yahoo ou Bybit. On utilise
    uniquement la source de verite TradingView »."""

    def setUp(self):
        from pathlib import Path
        self.src = (Path(__file__).parent / "align_bot.py").read_text(encoding="utf-8")
        self.wf = (Path(__file__).parent.parent / ".github" / "workflows" / "align-bot.yml").read_text(encoding="utf-8")

    def test_eteint_par_defaut(self):
        self.assertIn('os.environ.get("FAST_LAYER_ENABLED", "0")', self.src)
        self.assertNotIn('os.environ.get("FAST_LAYER_ENABLED", "1")', self.src)

    def test_le_robot_n_installe_plus_sa_bibliotheque(self):
        self.assertNotIn("requirements-fast-detector", self.wf)

    def test_les_signaux_ne_dependent_pas_de_lui(self):
        """Les entrees, SL et TP viennent des alertes TradingView par le bridge."""
        self.assertIn('r["require_tv_bridge"]', self.src)
