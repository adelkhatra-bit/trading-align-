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

    def test_indicator_watch_explains_market_activity_without_rsi_jargon(self):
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
            self.assertIn("Activité des échanges", message)
            self.assertIn("50 % plus élevée que d'habitude", message)
            self.assertIn("Contexte sur 15 minutes : SHORT (baisse)", detail)
            self.assertNotIn("RSI", message)
            self.assertNotIn("RSI", detail)
            self.assertIn("Activité des échanges sur 5 minutes : 50 % plus élevée que d'habitude", detail)
            self.assertIn("Activité des échanges sur 15 minutes : 50 % plus élevée que d'habitude", detail)
            self.assertIn("Source : test feed", detail)
            self.assertIn("ne donne pas, à elle seule, le sens", detail)
        finally:
            if old is None:
                ab.DERNIERS.pop("BTC", None)
            else:
                ab.DERNIERS["BTC"] = old


    def test_reversal_watch_explains_short_term_move_against_15min_context(self):
        state = {}
        item = ab._evenement_fast_vers_telegram(state, {
            "market": "GOLD", "state": "REVERSAL_WATCH", "price": 3785.87,
            "feed_source": "TradingView M3", "indicator_direction": "SHORT",
            "anticipation": "SHORT", "m1_direction": -1, "m3_direction": -1,
            "m5_direction": 0, "m15_direction": 1,
            "rsi_1m": 45.0, "rsi_3m": 47.0, "rsi_5m": 50.0, "rsi_15m": 58.0,
        })
        detail = state["fast_detail"]["GOLD"]
        message = "\n".join(item[1])
        self.assertIn("mouvement court terme", message.lower())
        self.assertIn("contexte sur 15 minutes : long (hausse)", detail.lower())
        self.assertIn("simple rebond ou une correction", detail.lower())
        self.assertIn("ce n'est pas encore un retournement confirmé", detail.lower())
        self.assertNotIn("RSI", message)
        self.assertNotIn("RSI", detail)
        self.assertIn("ne pas entrer", detail.lower())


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
        self.assertTrue(keyboard["inline_keyboard"][0][0]["url"].endswith("?start=ecran_btc"))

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
            self.assertIn("15-minute context: SHORT (down)", detail)
            self.assertNotIn("RSI", detail)
            self.assertNotIn("1.50x", detail)
            self.assertIn("Trading activity over 5 minutes: 50% higher than usual", detail)
            self.assertIn("Trading activity over 15 minutes: 50% higher than usual", detail)
            self.assertIn("Source: test feed", detail)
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
        self.assertIn("GOLD MOUVEMENT COURT TERME À SURVEILLER • HAUSSIER", fr)
        self.assertIn("M1 LONG", fr)
        self.assertIn("M5 SHORT", fr)
        self.assertIn("MOUVEMENT COURT TERME À SURVEILLER", fr)
        self.assertNotIn("RSI", fr)
        self.assertIn("SHORT-TERM MOVE TO WATCH", en)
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
        self.assertIn("MOUVEMENT COURT TERME À SURVEILLER", fr)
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
        self.assertIn("ENTRÉE PINE VALIDÉE — SCALPING APRÈS RETRACEMENT — LONGUE 🟢", fr)
        self.assertIn("PINE ENTRY CONFIRMED — SCALP AFTER PULLBACK — LONG 🟢", en)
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


if __name__ == "__main__":
    unittest.main()
