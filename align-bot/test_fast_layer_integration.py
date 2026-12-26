from __future__ import annotations

import os
import sys
import types
import unittest
from types import SimpleNamespace
from unittest import mock
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.modules.setdefault("websockets", types.SimpleNamespace(connect=None))

import align_bot as ab
import align_fast_detector as detector


class FastLayerTelegramIntegrationTests(unittest.TestCase):
    def setUp(self):
        while not ab.FAST_LAYER_EVENTS.empty():
            try:
                ab.FAST_LAYER_EVENTS.get_nowait()
            except Exception:
                break
        ab.FAST_LAYER_THREAD = None
        ab.FAST_LAYER_STOP.clear()

    def test_indicator_watch_explains_m15_rsi_and_real_volume_ratio(self):
        now = int(__import__("time").time())
        old = ab.DERNIERS.get("BTC")
        def bars(seconds):
            return [
                {"t": now - (22 - i) * seconds - 1, "v": 150.0 if i == 20 else 100.0,
                 "forming": False, "volume_source": "test feed"}
                for i in range(21)
            ]
        ab.DERNIERS["BTC"] = {"b5": bars(300), "b15": bars(900)}
        state = {}
        try:
            item = ab._evenement_fast_vers_telegram(state, {
                "market": "BTC", "state": "INDICATOR_WATCH", "price": 48200.0,
                "feed_source": "TradingView M3", "indicator_direction": "BAISSIER",
                "m1_direction": -1, "m3_direction": -1, "m5_direction": 0, "m15_direction": -1,
                "rsi_1m": 44.0, "rsi_3m": 47.0, "rsi_5m": 50.0, "rsi_15m": 48.0,
                "rsi_state": "NORMAL", "volume_state": "OK",
            })
            detail = state["fast_detail"]["BTC"]
            message = "\n".join(item[1])
            self.assertIn("Vol M5 1.50x", message)
            self.assertIn("M15 1.50x", message)
            self.assertIn("Biais M15 : SHORT", detail)
            self.assertIn("RSI M15 : 48.0/100", detail)
            self.assertIn("Volume M5 : 1.50x", detail)
            self.assertIn("Volume M15 : 1.50x", detail)
            self.assertIn("source test feed", detail)
            self.assertIn("valide seul une entrée", detail)
        finally:
            if old is None:
                ab.DERNIERS.pop("BTC", None)
            else:
                ab.DERNIERS["BTC"] = old

    def test_fast_channel_adds_savoir_plus_button_for_current_market_detail(self):
        state = {
            "canaux_marche": {"BTC": "-100123"},
            "fast_detail": {"BTC": "Détail BTC"},
        }
        with mock.patch.object(ab, "boutons_chaine_marche", return_value='{"inline_keyboard": [[{"text": "Menu", "url": "https://t.me/align_mtf_adel_bot"}]]}'), \
             mock.patch.object(ab, "_envoi_sur", return_value={"ok": True}) as send:
            result = ab._telegram_envoyer_fast_channel(state, "-100123", "Alerte BTC", {"BTC"})
        self.assertTrue(result["ok"])
        kwargs = send.call_args.kwargs
        keyboard = __import__("json").loads(kwargs["reply_markup"])
        self.assertEqual(keyboard["inline_keyboard"][0][0]["text"], "🧠 Savoir plus BTC")
        url = keyboard["inline_keyboard"][0][0]["url"]
        self.assertIn("?start=ecran_btc_", url)
        numero = url.rsplit("_", 1)[1]
        self.assertEqual(state["details_msg"][numero]["fr"], "Détail BTC")   # le bouton ouvre le détail de CE message

    def test_english_fast_detail_and_button_stay_in_english(self):
        now = int(__import__("time").time())
        old = ab.DERNIERS.get("BTC")
        def bars(seconds):
            return [
                {"t": now - (22 - i) * seconds - 1, "v": 150.0 if i == 20 else 100.0,
                 "forming": False, "volume_source": "test feed"}
                for i in range(21)
            ]
        ab.DERNIERS["BTC"] = {"b5": bars(300), "b15": bars(900)}
        state = {}
        try:
            ab._evenement_fast_vers_telegram(state, {
                "market": "BTC", "state": "INDICATOR_WATCH", "price": 48200.0,
                "feed_source": "TradingView M3", "indicator_direction": "BAISSIER",
                "m1_direction": -1, "m3_direction": -1, "m5_direction": 0, "m15_direction": -1,
                "rsi_1m": 44.0, "rsi_3m": 47.0, "rsi_5m": 50.0, "rsi_15m": 48.0,
                "rsi_state": "NORMAL", "volume_state": "OK",
            })
            detail = state["fast_detail_en"]["BTC"]
            self.assertIn("M15 bias: SHORT", detail)
            self.assertIn("RSI M15: 48.0/100", detail)
            self.assertIn("Volume M5: 1.50x", detail)
            self.assertIn("Volume M15: 1.50x", detail)
            self.assertNotIn("survente", detail)
        finally:
            if old is None:
                ab.DERNIERS.pop("BTC", None)
            else:
                ab.DERNIERS["BTC"] = old

    def test_english_fast_channel_uses_learn_more_button(self):
        state = {
            "canaux_marche": {"BTC": "-100123"},
            "fast_detail_en": {"BTC": "BTC detail"},
        }
        with mock.patch.object(ab, "LANG_EN", {"-100123"}), \
             mock.patch.object(ab, "boutons_chaine_marche", return_value='{"inline_keyboard": []}'), \
             mock.patch.object(ab, "_envoi_sur", return_value={"ok": True}) as send:
            result = ab._telegram_envoyer_fast_channel(state, "-100123", "BTC alert", {"BTC"})
        self.assertTrue(result["ok"])
        keyboard = __import__("json").loads(send.call_args.kwargs["reply_markup"])
        self.assertEqual(keyboard["inline_keyboard"][0][0]["text"], "🧠 Learn more BTC")

    def test_indicator_reversal_watch_is_routed_as_non_entry_market_alert(self):
        item = ab._evenement_fast_vers_telegram({}, {
            "market": "GOLD",
            "state": "REVERSAL_WATCH",
            "price": 3781.25,
            "feed_source": "TradingView M3",
            "indicator_direction": "HAUSSIER",
            "anticipation": "HAUSSIER",
            "m1_direction": 1,
            "m3_direction": 1,
            "m5_direction": -1,
            "m15_direction": -1,
            "rsi_1m": 56.0,
            "rsi_3m": 53.0,
            "rsi_5m": 47.0,
            "rsi_15m": 42.0,
            "rsi_state": "NORMAL",
            "volume_state": "OK",
        })
        fr = "\n".join(item[1])
        en = "\n".join(item[2])
        self.assertEqual(item[0], {"GOLD"})
        self.assertTrue(item[4])
        self.assertIn("GOLD RETOURNEMENT EN FORMATION • HAUSSIER", fr)
        self.assertIn("M1 LONG", fr)
        self.assertIn("M5 SHORT", fr)
        self.assertIn("RSI M1/M3/M5/M15", fr)
        self.assertIn("REVERSAL FORMING", en)
        self.assertFalse(ab.est_entree(fr))
        self.assertFalse(ab.contient_niveaux(fr))

    def test_indicator_confluence_watch_is_routed_without_trade_levels(self):
        item = ab._evenement_fast_vers_telegram({}, {
            "market": "BTC",
            "state": "INDICATOR_WATCH",
            "price": 48200.0,
            "feed_source": "TradingView M3",
            "indicator_direction": "BAISSIER",
            "m1_direction": -1,
            "m3_direction": -1,
            "m5_direction": 0,
            "m15_direction": -1,
            "rsi_1m": 44.0,
            "rsi_3m": 47.0,
            "rsi_5m": 50.0,
            "rsi_15m": 48.0,
            "rsi_state": "NORMAL",
            "volume_state": "OK",
        })
        fr = "\n".join(item[1])
        self.assertEqual(item[0], {"BTC"})
        self.assertTrue(item[4])
        self.assertIn("CONFLUENCE MICRO EN FORMATION", fr)
        self.assertIn("M1 SHORT", fr)
        self.assertIn("M3 SHORT", fr)
        self.assertIn("M15 SHORT", fr)
        self.assertFalse(ab.est_entree(fr))
        self.assertFalse(ab.contient_niveaux(fr))

    def test_candidate_setup_shows_fresh_indicative_levels_without_authorizing_entry(self):
        event = {
            "market": "BTC",
            "state": "SETUP",
            "price": 100.0,
            "distance_pct": 0.0,
            "feed_source": "TradingView M3",
            "plan": SimpleNamespace(
                direction="LONG", candidate_only=True, candidate_score=65,
                fresh_now=True, bridge_snapshot_fresh=True, strategy_valid=True,
                geometry_valid=True, has_levels=True, confirmed=False,
                strategy="SCALPING", entry_timeframe="M1",
                entry=100.0, entry_low=99.0, entry_high=101.0,
                sl=95.0, tp1=110.0, tp2=115.0,
            ),
        }
        item = ab._evenement_fast_vers_telegram({}, event)
        fr = "\n".join(item[1])
        en = "\n".join(item[2])
        self.assertTrue(item[4])
        self.assertIn("NIVEAUX INDICATIFS", fr)
        self.assertIn("PLAN INDICATIF NON CONFIRMÉ", fr)
        self.assertIn("Entry envisagée : 100.00", fr)
        self.assertIn("SL : 95.00", fr)
        self.assertIn("TP1 : 110.00", fr)
        self.assertIn("INDICATIVE LEVELS", en)
        self.assertFalse(ab.est_entree(fr))
        self.assertTrue(ab.contient_niveaux(fr))
        message = ab.Msg(fr)
        message.marches = frozenset(item[0])
        message.fast_layer = item[4]
        self.assertEqual(
            ab.destinataires_message({"canaux_marche": {"BTC": "-100123"}}, set(), message),
            ["-100123"],
        )

    def test_candidate_plan_can_never_be_serialized_as_entry_ready(self):
        plan = SimpleNamespace(
            candidate_only=True, fresh_now=True, confirmed=True,
            entry_triggered=True, price_on_decision_side=True,
            active_feed_fresh=True, rr_valid=True,
            direction="LONG", entry=100, sl=95, tp1=110, tp2=115,
            entry_low=99, entry_high=101, entry_timeframe="M1",
        )
        self.assertIsNone(ab._evenement_fast_vers_telegram(
            {}, {"market": "BTC", "state": "ENTRY_READY", "plan": plan}
        ))

    def test_prealert_uses_market_scope_and_never_contains_trade_levels(self):
        event = {
            "market": "BTC",
            "state": "PREALERTE",
            "price": 100.0,
            "distance_pct": 0.02,
            "feed_source": "Binance BTCUSDT",
            "plan": SimpleNamespace(direction="LONG"),
        }
        ab.FAST_LAYER_EVENTS.put(event)
        events = []
        self.assertEqual(ab.ajouter_evenements_fast({}, events), 1)
        self.assertEqual(events[0][0], {"BTC"})
        self.assertFalse(ab.contient_niveaux("\n".join(events[0][1])))
        self.assertIn("PRÉALERTE", "\n".join(events[0][1]))
        self.assertIn("PRE-ALERT", "\n".join(events[0][2]))

    def test_prealert_displays_levels_only_for_a_fresh_complete_candidate(self):
        plan = SimpleNamespace(
            direction="SHORT", candidate_only=True, candidate_score=72,
            fresh_now=True, bridge_snapshot_fresh=True, strategy_valid=True,
            geometry_valid=True, has_levels=True, confirmed=False,
            strategy="SCALPING", entry_timeframe="M1",
            entry=100.0, entry_low=99.5, entry_high=100.5,
            sl=103.0, tp1=94.0, tp2=91.0,
        )
        item = ab._evenement_fast_vers_telegram({}, {
            "market": "GOLD", "state": "PREALERTE", "price": 100.8,
            "distance_pct": 0.02, "feed_source": "TradingView M3", "plan": plan,
        })
        fr = "\n".join(item[1])
        self.assertIn("PRÉALERTE", fr)
        self.assertIn("SHORT", fr)
        self.assertIn("Entry envisagée : 100.00", fr)
        self.assertIn("SL : 103.00", fr)
        self.assertIn("TP1 : 94.00", fr)
        self.assertIn("PLAN INDICATIF NON CONFIRMÉ", fr)
        self.assertFalse(ab.est_entree(fr))

    def test_stale_plan_notice_is_market_scoped_and_hides_old_levels(self):
        event = {
            "market": "GOLD",
            "state": "SETUP_PLAN_STALE",
            "price": 2000.0,
            "distance_pct": 0.0,
            "feed_source": "Bybit XAUUSDT",
            "plan": SimpleNamespace(direction="SHORT"),
        }
        ab.FAST_LAYER_EVENTS.put(event)
        events = []
        self.assertEqual(ab.ajouter_evenements_fast({}, events), 1)
        fr = "\n".join(events[0][1])
        self.assertEqual(events[0][0], {"GOLD"})
        self.assertIn("niveaux masqués", fr)
        self.assertFalse(ab.contient_niveaux(fr))

    def test_entry_ready_uses_canonical_pine_entry_template_and_market_route(self):
        plan = detector.Plan(
            symbol="BTCUSD", fresh=True, entry=100.0, sl=95.0, tp1=110.0,
            tp2=115.0, entry_low=99.0, entry_high=101.0, direction="LONG",
            entry_triggered=True, confirmed=True, price_on_decision_side=True, active_feed_fresh=True,
            strategy="SCALPING", entry_timeframe="M1",
        )
        event = {
            "market": "BTC", "state": "ENTRY_READY", "price": 100.0,
            "distance_pct": 0.0, "feed_source": "Binance BTCUSDT", "plan": plan,
        }
        ab.FAST_LAYER_EVENTS.put(event)
        events = []
        self.assertEqual(ab.ajouter_evenements_fast({}, events), 1)
        fr = "\n".join(events[0][1])
        en = "\n".join(events[0][2])
        self.assertEqual(events[0][0], {"BTC"})
        self.assertTrue(ab.est_entree(fr))
        self.assertTrue(ab.contient_niveaux(fr))
        self.assertIn("ENTRÉE PINE VALIDÉE", fr)
        self.assertTrue(ab.est_entree(en))
        self.assertIn("clôture M1 confirmée", fr)
        self.assertIn("plan M15", fr)
        self.assertIn("aucune exécution broker automatique", fr)

    def test_fast_entry_shares_deduplication_key_with_normal_pine_engine(self):
        plan = detector.Plan(
            symbol="BTCUSD", fresh=True, entry=100.0, sl=95.0, tp1=110.0,
            tp2=115.0, entry_low=99.0, entry_high=101.0, direction="LONG",
            entry_triggered=True, confirmed=True, price_on_decision_side=True, active_feed_fresh=True,
            strategy="SCALPING", entry_timeframe="M1",
        )
        event = {
            "market": "BTC", "state": "ENTRY_READY", "price": 100.0,
            "distance_pct": 0.0, "feed_source": "Binance BTCUSDT", "plan": plan,
        }
        etat = {}
        first = []
        ab.FAST_LAYER_EVENTS.put(event)
        self.assertEqual(ab.ajouter_evenements_fast(etat, first), 1)
        mem = etat["al_mem"]["pine"]["BTC"]
        self.assertEqual(mem["sn_cle"], "1:100.0000:99.0000:101.0000:M1")

        second = []
        ab.FAST_LAYER_EVENTS.put(event)
        self.assertEqual(ab.ajouter_evenements_fast(etat, second), 0)
        self.assertEqual(second, [])

    def test_entry_ready_is_rejected_if_plan_is_stale_unconfirmed_or_rr_invalid(self):
        cases = [
            detector.Plan(
                symbol="BTCUSD", fresh=False, entry=100, sl=95, tp1=110,
                entry_low=99, entry_high=101, direction="LONG", entry_triggered=True,
                confirmed=True, price_on_decision_side=True, active_feed_fresh=True,
            ),
            detector.Plan(
                symbol="BTCUSD", fresh=True, entry=100, sl=95, tp1=110,
                entry_low=99, entry_high=101, direction="LONG", entry_triggered=True,
                confirmed=False, price_on_decision_side=True, active_feed_fresh=True,
            ),
            detector.Plan(
                symbol="BTCUSD", fresh=True, entry=100, sl=95, tp1=106,
                entry_low=99, entry_high=101, direction="LONG", entry_triggered=True,
                confirmed=True, price_on_decision_side=True, active_feed_fresh=True,
            ),
        ]
        for plan in cases:
            with self.subTest(plan=plan):
                self.assertIsNone(ab._evenement_fast_vers_telegram(
                    {}, {"market": "BTC", "state": "ENTRY_READY", "plan": plan}
                ))

    def test_fast_queue_is_dispatched_by_main_loop_through_existing_router(self):
        event = {
            "market": "BTC", "state": "PREALERTE", "price": 100.0,
            "distance_pct": 0.02, "feed_source": "Binance BTCUSDT",
            "plan": SimpleNamespace(direction="LONG"),
        }
        ab.FAST_LAYER_EVENTS.put(event)
        with mock.patch.object(ab, "TOKEN", "test-token"), \
             mock.patch.object(ab, "diffuser_evenements") as dispatch:
            self.assertEqual(ab.diffuser_evenements_fast_en_attente({}, {"42"}), 1)
        dispatch.assert_called_once()
        self.assertEqual(dispatch.call_args.args[2][0][0], {"BTC"})
        self.assertFalse(ab.contient_niveaux("\n".join(dispatch.call_args.args[2][0][1])))

    def test_mtf_touch_becomes_a_non_actionable_fast_telegram_alert(self):
        event = {
            "market": "BTC",
            "state": "MTF_TOUCH",
            "price": 100.0,
            "distance_pct": 0.0,
            "feed_source": "Binance BTCUSDT",
            "plan": SimpleNamespace(direction="LONG"),
        }
        item = ab._evenement_fast_vers_telegram({}, event)
        fr = "\n".join(item[1])
        self.assertTrue(item[4])
        self.assertIn("CONFLUENCE M1/M3/M5", fr)
        self.assertIn("Aucune entrée autorisée", fr)
        self.assertFalse(ab.est_entree(fr))
        self.assertFalse(ab.contient_niveaux(fr))

    def test_fast_prealerts_route_to_the_matching_market_channel(self):
        event = {
            "market": "BTC",
            "state": "PREALERTE",
            "price": 100.0,
            "distance_pct": 0.02,
            "feed_source": "Binance BTCUSDT",
            "plan": SimpleNamespace(direction="LONG"),
        }
        item = ab._evenement_fast_vers_telegram({}, event)
        self.assertEqual(len(item), 5)
        self.assertTrue(item[4])
        message = ab.Msg("\n".join(item[1]))
        message.marches = frozenset(item[0])
        message.fast_layer = item[4]
        state = {"canaux_marche": {"BTC": "-100123"}}
        self.assertEqual(ab.destinataires_message(state, set(), message), ["-100123"])

    def test_fast_channel_pull_authorization_allows_only_marked_indicative_levels(self):
        state = {"canaux_marche": {"BTC": "-100123", "GOLD": "-100456"}}
        context = ab.TELEGRAM_PULL_CONTEXT
        old_chat = getattr(context, "fast_layer_channel_chat_id", None)
        old_markets = getattr(context, "fast_layer_channel_markets", None)
        context.fast_layer_channel_chat_id = "-100123"
        context.fast_layer_channel_markets = frozenset({"BTC"})
        message = "🟡 ALIGN FAST — BTC PRÉALERTE\n📍 Approche de la zone Pine M15"
        indicative = (
            message + "\n📌 NIVEAUX INDICATIFS SCALPING/M1 • LONG"
            + "\n🎯 Entry envisagée : 100.00 • zone 99.00–101.00"
            + "\n🛡 SL : 95.00 • TP1 : 110.00 • TP2 : 115.00"
            + "\n⚠️ PLAN INDICATIF NON CONFIRMÉ — ce n'est PAS une entrée immédiate."
        )
        try:
            with mock.patch.object(ab, "TELEGRAM_PULL_MODE", True), \
                 mock.patch.object(ab, "DERNIER_ETAT", state):
                self.assertTrue(ab._telegram_sortant_autorise(
                    "sendMessage", {"chat_id": "-100123", "text": message}
                ))
                self.assertTrue(ab._telegram_sortant_autorise(
                    "sendMessage", {"chat_id": "-100123", "text": indicative}
                ))
                self.assertFalse(ab._telegram_sortant_autorise(
                    "sendMessage", {"chat_id": "-100456", "text": indicative}
                ))
                self.assertFalse(ab._telegram_sortant_autorise(
                    "sendMessage", {"chat_id": "-100123", "text": message + "\nSL 95.00"}
                ))
                self.assertFalse(ab._telegram_sortant_autorise(
                    "sendMessage", {"chat_id": "-100123", "text": indicative + "\nENTRY READY"}
                ))
        finally:
            context.fast_layer_channel_chat_id = old_chat
            context.fast_layer_channel_markets = old_markets

    def test_detector_is_enabled_by_default_but_can_be_disabled_explicitly(self):
        with mock.patch.dict(os.environ, {"ALIGN_FAST_LAYER_ENABLED": "0"}):
            self.assertFalse(ab._demarrer_detecteur_rapide())
        with mock.patch.dict(os.environ, {"ALIGN_FAST_LAYER_ENABLED": "1"}), \
             mock.patch.object(ab.threading, "Thread") as thread:
            self.assertTrue(ab._demarrer_detecteur_rapide())
            thread.assert_called_once()
            self.assertTrue(thread.call_args.kwargs["daemon"])
            self.assertEqual(thread.call_args.kwargs["name"], "ALIGN-Fast-Detector")


    def test_retracement_event_is_watch_only_and_market_scoped(self):
        item = ab._evenement_fast_vers_telegram({}, {
            "market": "GOLD", "state": "RETRACEMENT", "price": 2000.0,
            "distance_pct": 0.02, "feed_source": "TradingView M1",
            "plan": SimpleNamespace(direction="SHORT"),
        })
        fr = "\n".join(item[1])
        en = "\n".join(item[2])
        self.assertEqual(item[0], {"GOLD"})
        self.assertTrue(item[4])
        self.assertIn("RETRACEMENT M1/M3", fr)
        self.assertIn("aucun ordre broker", fr.lower())
        self.assertIn("PULLBACK", en)
        self.assertFalse(ab.est_entree(fr))
        self.assertFalse(ab.contient_niveaux(fr))

    def test_micro_resumption_entry_uses_pine_levels_and_never_calls_broker(self):
        plan = detector.Plan(
            symbol="BTCUSD", fresh=True, entry=100.0, sl=95.0, tp1=110.0,
            tp2=115.0, entry_low=99.0, entry_high=101.0, direction="LONG",
            entry_triggered=False, confirmed=True, price_on_decision_side=True,
            active_feed_fresh=True, strategy="SCALPING", entry_timeframe="M1",
            m1_direction=1, m3_direction=1, m5_direction=1,
            m1_fresh=True, m3_fresh=True, m5_fresh=True,
        )
        event = {
            "market": "BTC", "state": "ENTRY_READY", "price": 100.0,
            "distance_pct": 0.0, "feed_source": "TradingView M1",
            "trigger_source": "RETRACEMENT_M1_M3", "plan": plan,
        }
        item = ab._evenement_fast_vers_telegram({}, event)
        fr = "\n".join(item[1])
        en = "\n".join(item[2])
        self.assertEqual(item[0], {"BTC"})
        self.assertFalse(item[4])
        self.assertTrue(ab.est_entree(fr))
        self.assertTrue(ab.contient_niveaux(fr))
        self.assertIn("SIGNAL D’ENTRÉE CONFIRMÉ — SCALPING APRÈS RETRACEMENT", fr)
        self.assertIn("reprise M1/M3", fr)
        self.assertIn("aucune exécution broker automatique", fr)
        self.assertIn("no broker order is sent", en)

    def test_micro_entry_is_rejected_when_m5_still_opposes_the_plan(self):
        plan = detector.Plan(
            symbol="BTCUSD", fresh=True, entry=100.0, sl=95.0, tp1=110.0,
            tp2=115.0, entry_low=99.0, entry_high=101.0, direction="LONG",
            entry_triggered=False, confirmed=True, price_on_decision_side=True,
            active_feed_fresh=True, strategy="SCALPING", entry_timeframe="M1",
            m1_direction=1, m3_direction=1, m5_direction=-1,
            m1_fresh=True, m3_fresh=True, m5_fresh=True,
        )
        self.assertFalse(plan.retracement_resume_confirmed)
        self.assertIsNone(ab._evenement_fast_vers_telegram({}, {
            "market": "BTC", "state": "ENTRY_READY", "price": 100.0,
            "trigger_source": "RETRACEMENT_M1_M3", "plan": plan,
        }))



    def test_market_activity_is_routed_without_a_pine_plan_or_trade_levels(self):
        event = {
            "market": "BTC", "state": "MARKET_ACTIVE", "price": 100250.0,
            "feed_source": "Bybit BTCUSDT", "activity_window_s": 60,
            "activity_range_pct": 0.18, "net_change_pct": 0.14,
            "impulse_direction": "HAUSSIER", "sample_count": 24, "plan": None,
        }
        item = ab._evenement_fast_vers_telegram({}, event)
        fr = "\n".join(item[1])
        en = "\n".join(item[2])

        self.assertEqual(item[0], {"BTC"})
        self.assertTrue(item[4])
        self.assertIn("MARCHÉ EN FORTE AGITATION", fr)
        self.assertIn("AMPLITUDE", fr.upper())
        self.assertIn("IMPULSION HAUSSIÈRE", fr)
        self.assertIn("aucun niveau d'entrée", fr.lower())
        self.assertIn("aucun ordre broker", fr.lower())
        self.assertIn("MARKET HIGH ACTIVITY", en)
        compact_fr = "\n".join(ab.regrouper_alertes([item[1]]))
        compact_en = "\n".join(ab.regrouper_alertes([item[2]]))
        self.assertEqual(len(compact_fr.splitlines()), 4)
        self.assertEqual(len(compact_en.splitlines()), 4)
        self.assertIn("aucun ordre broker", compact_fr.lower())
        self.assertIn("no broker order", compact_en.lower())
        self.assertFalse(ab.est_entree(compact_fr))
        self.assertFalse(ab.contient_niveaux(compact_fr))

        ab.FAST_LAYER_EVENTS.put(event)
        routed = []
        self.assertEqual(ab.ajouter_evenements_fast({}, routed), 1)
        self.assertEqual(routed[0][0], {"BTC"})
        self.assertTrue(routed[0][4])

    def test_market_activity_without_a_plan_routes_only_to_its_market(self):
        event = {
            "market": "GOLD", "state": "MARKET_ACTIVE", "price": 4001.5,
            "feed_source": "Bybit XAUUSDT", "activity_window_s": 60,
            "activity_range_pct": 0.09, "net_change_pct": -0.06,
            "impulse_direction": "BAISSIER", "plan": None,
        }
        item = ab._evenement_fast_vers_telegram({}, event)
        fr = "\n".join(item[1])
        self.assertEqual(item[0], {"GOLD"})
        self.assertIn("IMPULSION BAISSIÈRE", fr)
        self.assertIn("aucun niveau d'entrée", fr.lower())
        compact_fr = "\n".join(ab.regrouper_alertes([item[1]]))
        self.assertEqual(len(compact_fr.splitlines()), 4)
        self.assertIn("aucun ordre broker", compact_fr.lower())
        self.assertFalse(ab.contient_niveaux(compact_fr))

    def test_market_activity_is_rejected_for_unsupported_market(self):
        event = {
            "market": "NASDAQ", "state": "MARKET_ACTIVE", "price": 100.0,
            "activity_window_s": 60, "activity_range_pct": 0.2,
            "net_change_pct": 0.2, "impulse_direction": "HAUSSIER",
        }
        self.assertIsNone(ab._evenement_fast_vers_telegram({}, event))


class NiveauxIndicatifsArriventSurTelegramTests(unittest.TestCase):
    """Le plan candidat Pine (Entry envisagée / SL / TP, NON confirmé) est fabriqué sur 12 lignes par le détecteur rapide ;
    une étape d'envoi le coupait à 4 lignes, donc l'abonné ne voyait jamais les niveaux. Ces tests suivent le VRAI chemin d'envoi."""

    CANAUX = {"BTC": "-100123", "GOLD": "-100456"}

    @staticmethod
    def _plan(direction="SHORT", **extra):
        base = dict(
            direction=direction, candidate_only=True, candidate_score=49,
            fresh_now=True, bridge_snapshot_fresh=True, strategy_valid=True,
            geometry_valid=True, has_levels=True, confirmed=False,
            strategy="SCALPING", entry_timeframe="M1",
            entry=47857.18, entry_low=47840.0, entry_high=47880.0,
            sl=48068.39, tp1=47514.98, tp2=47400.0,
        )
        base.update(extra)
        return SimpleNamespace(**base)

    def _evenement(self, market="BTC", state="SETUP", price=47850.99, plan=None):
        return ab._evenement_fast_vers_telegram({}, {
            "market": market, "state": state, "price": price, "distance_pct": 0.0,
            "feed_source": "TradingView M15", "plan": plan if plan is not None else self._plan(),
        })

    def _diffuse(self, evts, english=(), state_extra=None):
        etat = {"canaux_marche": dict(self.CANAUX), "canal": ""}
        etat.update(state_extra or {})
        envois = []

        def faux_http(url, data=None, *args, **kwargs):
            envois.append(dict(__import__("urllib.parse", fromlist=["parse_qsl"]).parse_qsl(data.decode())))
            return {"ok": True, "result": {"message_id": len(envois)}}

        with mock.patch.object(ab, "http_json", side_effect=faux_http), \
             mock.patch.object(ab, "TELEGRAM_PULL_MODE", True), \
             mock.patch.object(ab, "DERNIER_ETAT", etat), \
             mock.patch.object(ab, "TOKEN", "test-token"), \
             mock.patch.object(ab, "TELEGRAM_HTML", True), \
             mock.patch.object(ab, "LANG_EN", set(english)), \
             mock.patch.object(ab, "boutons_chaine_marche", return_value='{"inline_keyboard": []}'):
            ab.diffuser_evenements(etat, set(), evts)
        return envois

    def test_regroupement_garde_le_bloc_entier_seulement_sur_la_chaine(self):
        item = self._evenement()
        fr = item[1]
        self.assertEqual(len(fr), 12)
        self.assertEqual(ab.regrouper_alertes([fr], garder_niveaux_indicatifs=True), fr)
        # Envois privés : coupe d'origine, aucun niveau ne peut y passer.
        coupe = "\n".join(ab.regrouper_alertes([fr]))
        self.assertEqual(len(coupe.splitlines()), 4)
        self.assertFalse(ab.contient_niveaux(coupe))
        # Sans niveaux indicatifs : rien ne change (4 lignes maximum).
        sans = self._evenement(plan=self._plan(fresh_now=False))
        self.assertEqual(len(ab.regrouper_alertes([sans[1]], garder_niveaux_indicatifs=True)), 4)

    @mock.patch.object(ab, "LECTURE_ANCIENNE_ACTIVE", True)      # ancien moteur : mécanisme gardé, éteint en service
    def test_le_message_complet_arrive_dans_la_chaine_btc_seulement(self):
        envois = self._diffuse([self._evenement()])
        self.assertEqual([e["chat_id"] for e in envois], ["-100123"])
        texte = envois[0]["text"]
        for attendu in ("NIVEAUX INDICATIFS", "Entry envisagée", "47,857.18", "48,068.39",
                        "47,514.98", "47,400.00", "PLAN INDICATIF NON", "Plan candidat Pine", "49/100"):
            self.assertIn(attendu, texte)
        self.assertNotIn("<blockquote", texte)      # visible, pas caché derrière « voir plus »
        self.assertNotIn("NASDAQ", texte.upper())

    @mock.patch.object(ab, "LECTURE_ANCIENNE_ACTIVE", True)      # ancien moteur : mécanisme gardé, éteint en service
    def test_gold_ne_recoit_jamais_les_niveaux_du_btc(self):
        envois = self._diffuse([self._evenement(market="BTC")])
        self.assertNotIn("-100456", [e["chat_id"] for e in envois])
        envois = self._diffuse([self._evenement(
            market="GOLD", price=4001.5,
            plan=self._plan(entry=4003.0, entry_low=3999.0, entry_high=4006.0, sl=4015.0, tp1=3985.0, tp2=3970.0))])
        self.assertEqual([e["chat_id"] for e in envois], ["-100456"])
        self.assertIn("4,003.00", envois[0]["text"])
        self.assertNotIn("47,857", envois[0]["text"])

    @mock.patch.object(ab, "LECTURE_ANCIENNE_ACTIVE", True)      # ancien moteur : mécanisme gardé, éteint en service
    def test_chaine_anglaise_recoit_les_niveaux_en_anglais(self):
        envois = self._diffuse([self._evenement()], english={"-100123"})
        texte = envois[0]["text"]
        self.assertIn("INDICATIVE LEVELS", texte)
        self.assertIn("47,857.18", texte)
        self.assertNotIn("NIVEAUX INDICATIFS", texte)

    @mock.patch.object(ab, "LECTURE_ANCIENNE_ACTIVE", True)      # ancien moteur : mécanisme gardé, éteint en service
    def test_niveaux_non_confirmes_jamais_presentes_comme_une_entree(self):
        envois = self._diffuse([self._evenement()])
        texte = " ".join(envois[0]["text"].replace("<b>", "").replace("</b>", "").split())   # la mise en page coupe les lignes
        self.assertFalse(ab.est_entree(texte))
        self.assertIn("PLAN INDICATIF NON CONFIRMÉ", texte)
        self.assertIn("ce n'est PAS une entrée immédiate", texte)

    def test_plan_perime_ou_non_frais_ne_montre_aucun_niveau(self):
        for extra in ({"fresh_now": False}, {"bridge_snapshot_fresh": False}, {"geometry_valid": False}, {"has_levels": False}):
            with self.subTest(extra):
                envois = self._diffuse([self._evenement(plan=self._plan(**extra))])
                for e in envois:
                    self.assertNotIn("Entry envisagée", e["text"])
                    self.assertNotIn("47,857.18", e["text"])

    @mock.patch.object(ab, "LECTURE_ANCIENNE_ACTIVE", True)      # ancien moteur : mécanisme gardé, éteint en service
    def test_deux_evenements_meme_cycle_ne_perdent_pas_les_niveaux(self):
        agitation = ab._evenement_fast_vers_telegram({}, {
            "market": "BTC", "state": "MARKET_ACTIVE", "price": 47700.0, "feed_source": "Bybit BTCUSDT",
            "activity_window_s": 60, "activity_range_pct": 0.2, "net_change_pct": -0.15,
            "impulse_direction": "BAISSIER", "plan": None,
        })
        envois = self._diffuse([agitation, self._evenement()])
        avec_niveaux = [e for e in envois if "NIVEAUX INDICATIFS" in e["text"]]
        self.assertEqual(len(avec_niveaux), 1)
        self.assertIn("48,068.39", avec_niveaux[0]["text"])
        self.assertTrue(any("ATTENDS" in e["text"] for e in envois))   # titre neutre : le prix n'est pas encore dans la zone
        self.assertTrue(all(e["chat_id"] == "-100123" for e in envois))

    def test_garde_fou_accepte_la_consigne_mais_refuse_un_vrai_entry_ready(self):
        etat = {"canaux_marche": dict(self.CANAUX), "canal": ""}
        fr = "\n".join(self._evenement()[1])
        self.assertIn("Attendre ENTRY READY", fr)
        faux_entry_ready = fr.replace("🟠 ALIGN FAST — BTC SETUP", "🟢 ALIGN FAST — BTC ENTRY READY")
        contexte = ab.TELEGRAM_PULL_CONTEXT
        anciens = (getattr(contexte, "fast_layer_channel_chat_id", None), getattr(contexte, "fast_layer_channel_markets", None))
        contexte.fast_layer_channel_chat_id = "-100123"
        contexte.fast_layer_channel_markets = frozenset({"BTC"})
        try:
            with mock.patch.object(ab, "TELEGRAM_PULL_MODE", True), mock.patch.object(ab, "DERNIER_ETAT", etat):
                self.assertTrue(ab._telegram_sortant_autorise("sendMessage", {"chat_id": "-100123", "text": fr}))
                self.assertFalse(ab._telegram_sortant_autorise("sendMessage", {"chat_id": "-100123", "text": faux_entry_ready}))
                # Chaîne GOLD, chat privé : jamais de niveaux BTC.
                self.assertFalse(ab._telegram_sortant_autorise("sendMessage", {"chat_id": "-100456", "text": fr}))
                self.assertFalse(ab._telegram_sortant_autorise("sendMessage", {"chat_id": "424242", "text": fr}))
        finally:
            contexte.fast_layer_channel_chat_id, contexte.fast_layer_channel_markets = anciens

    def test_message_long_sans_niveaux_garde_le_repli_voir_plus(self):
        envois = []

        def faux_http(url, data=None, *args, **kwargs):
            envois.append(dict(__import__("urllib.parse", fromlist=["parse_qsl"]).parse_qsl(data.decode())))
            return {"ok": True, "result": {"message_id": 1}}

        longue = "\n".join(["🟠 ALIGN FAST — BTC SETUP"] + [f"ℹ️ ligne d'information numéro {k}" for k in range(1, 14)])
        with mock.patch.object(ab, "http_json", side_effect=faux_http), \
             mock.patch.object(ab, "TELEGRAM_PULL_MODE", False), \
             mock.patch.object(ab, "TELEGRAM_HTML", True), \
             mock.patch.object(ab, "LANG_EN", set()), \
             mock.patch.object(ab, "DERNIER_ETAT", {}), \
             mock.patch.object(ab, "TOKEN", "test-token"):
            ab.telegram("sendMessage", chat_id="-100123", text=longue)
        self.assertIn("<blockquote expandable>", envois[0]["text"])



class RetracementWatchTelegramTests(unittest.TestCase):
    def test_h1_h4_m15_retracement_watch_is_clear_bilingual_and_never_an_entry(self):
        state = {}
        event = {
            "market": "BTC",
            "state": "RETRACEMENT_WATCH",
            "price": 47800.0,
            "feed_source": "TradingView M1",
            "indicator_direction": "HAUSSIER",
            "indicator_reason": "H4 et H1 restent haussières ; M15 corrige en sens opposé.",
            "indicator_reason_en": "H4 and H1 remain bullish; M15 is correcting against them.",
            "h1_direction": 1,
            "h4_direction": 1,
            "m15_direction": -1,
            "m1_direction": -1,
            "m3_direction": -1,
            "m5_direction": 0,
            "plan": None,
        }
        item = ab._evenement_fast_vers_telegram(state, event)
        self.assertIsNotNone(item)
        fr = "\\n".join(item[1])
        en = "\\n".join(item[2])
        self.assertIn("RETRACEMENT POSSIBLE", fr)
        self.assertIn("H4 LONG • H1 LONG", fr)
        self.assertIn("correction M15 SHORT", fr)
        self.assertIn("clôture M5", fr)
        self.assertIn("POSSIBLE PULLBACK", en)
        self.assertIn("H4 LONG • H1 LONG", en)
        self.assertIn("M15 correction SHORT", en)
        self.assertIn("M5 close", en)
        self.assertIn("H4 and H1 remain bullish", en)
        self.assertNotIn("haussières", en)
        self.assertNotIn("Entry :", fr)
        self.assertNotIn("SL :", fr)
        self.assertNotIn("TP1 :", fr)
        self.assertNotIn("Entry:", en)
        self.assertNotIn("SL:", en)
        self.assertNotIn("TP1:", en)
        self.assertIn("H1 LONG • H4 LONG", state["fast_detail"]["BTC"])
        self.assertIn("H1 LONG • H4 LONG", state["fast_detail_en"]["BTC"])


if __name__ == "__main__":
    unittest.main()
