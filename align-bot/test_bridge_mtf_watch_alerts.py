"""Regression tests for watch-only MTF alerts when Pine M15 has no confirmed plan."""
import unittest
import json
from unittest.mock import patch

import align_bot as ab


NOW = 1_800_000_000


def bridge_with_directions(directions, stale=None):
    snapshots = {}
    for (tf, _), direction in zip(ab.TELEGRAM_TF_VIEWS, directions):
        snapshots[tf] = {
            "fresh": tf != stale,
            "direction": direction,
            "barTime": NOW * 1000,
        }
    return {"available": stale is None, "snapshots": snapshots}


class BridgeMtfWatchTests(unittest.TestCase):
    def test_nine_of_twelve_fresh_bullish_snapshots_create_watch_only_summary_without_plan(self):
        bridge = bridge_with_directions([1] * 9 + [-1] * 3)
        result = ab.resume_alignement_tradingview(
            {"tv_indicator_mtf": bridge},
            {"available": False, "reason": "Pine WAIT"},
        )
        self.assertIsNotNone(result)
        self.assertEqual(result["direction"], 1)
        self.assertEqual(result["count"], 9)
        self.assertEqual(result["total"], 12)
        self.assertFalse(result["plan_confirmed"])
        self.assertTrue(any("M1" in line and "M3" in line and "M5" in line for line in result["lines"]))
        self.assertIn("plan Pine M15 non confirmé", result["lines"][-1])
        self.assertIn("aucun Entry/SL/TP", result["lines"][-1])

    def test_seven_of_twelve_does_not_create_watch_alert(self):
        bridge = bridge_with_directions([1, -1, 0] + [1] * 6 + [-1] * 3)
        self.assertIsNone(ab.resume_alignement_tradingview(
            {"tv_indicator_mtf": bridge},
            {"available": False, "reason": "Pine WAIT"},
        ))

    def test_two_of_three_fresh_micro_timeframes_create_watch_when_global_threshold_is_not_met(self):
        bridge = bridge_with_directions([1, 1, 0] + [0] * 9)
        result = ab.resume_alignement_tradingview(
            {"tv_indicator_mtf": bridge},
            {"available": False, "reason": "Pine WAIT"},
        )
        self.assertIsNotNone(result)
        self.assertEqual(result["direction"], 1)
        self.assertEqual(result["count"], 2)
        self.assertEqual(result["total"], 3)
        self.assertEqual(result["scope"], "MICRO")
        self.assertEqual(result["threshold"], 2)
        self.assertFalse(result["plan_confirmed"])
        self.assertIn("Préalerte M1/M3/M5 uniquement", result["lines"][-1])

    def test_micro_watch_is_blocked_by_a_fresh_opposing_timeframe(self):
        bridge = bridge_with_directions([1, 1, -1] + [0] * 9)
        self.assertIsNone(ab.resume_alignement_tradingview(
            {"tv_indicator_mtf": bridge},
            {"available": False, "reason": "Pine WAIT"},
        ))

    def test_micro_watch_is_blocked_when_one_of_m1_m3_m5_is_stale(self):
        bridge = bridge_with_directions([1, 1, 0] + [0] * 9, stale="M3")
        self.assertIsNone(ab.resume_alignement_tradingview(
            {"tv_indicator_mtf": bridge},
            {"available": False, "reason": "Pine WAIT"},
        ))

    def test_evenements_pine_emits_micro_watch_for_m1_m3_m5_without_entry_levels(self):
        bridge = bridge_with_directions([1, 1, 0] + [0] * 9)
        market = {
            "require_tv_bridge": True,
            "tv_indicator_mtf": bridge,
            "dirs": [1] * 11,
            "sqzs": [0] * 11,
            "comp": 0,
            "m1": [],
            "b15": [],
            "atr": 0,
            "ret_dir": 0,
            "ret_conf": False,
            "sniper": None,
        }
        with (
            patch.object(ab, "etat_marche_hb", return_value=("ouvert", None)),
            patch.object(ab, "hb_etat_surveille", return_value={"d": 1, "n": 2, "comp": 0}),
            patch.object(ab, "plan_indicateur", return_value={"available": False, "reason": "Pine WAIT"}),
        ):
            events = ab.evenements_pine({}, "BTC", market, {}, NOW)
        watch = [event for event in events if event["kind"] == "align_haut"]
        self.assertEqual(len(watch), 1)
        self.assertEqual(watch[0]["align_scope"], "MICRO")
        self.assertEqual(watch[0]["threshold"], 2)
        message_state = {}
        text = "\n".join(ab.texte_pine(message_state, watch[0]))
        self.assertEqual(text.splitlines()[0], "🟠 BTC")
        self.assertIn("PRÉALERTE MTF — SURVEILLANCE • PAS D'ENTRÉE", text)
        self.assertEqual(text.count("BTC"), 1)
        self.assertLess(text.index("AUCUNE ENTRÉE"), text.index("Dernières bougies clôturées"))
        self.assertIn("plan principal sur 15 minutes non confirmé", text)
        self.assertIn("prix en direct", text)
        self.assertNotIn("Entry :", text)
        self.assertIn("CE QUE SIGNIFIE CETTE ALERTE", message_state["fast_detail"]["BTC"])

    def test_one_stale_timeframe_fails_closed_for_watch_alert(self):
        bridge = bridge_with_directions([1] * 9 + [-1] * 3, stale="M3")
        self.assertIsNone(ab.resume_alignement_tradingview(
            {"tv_indicator_mtf": bridge},
            {"available": False, "reason": "Pine WAIT"},
        ))

    def test_confirmed_plan_keeps_plan_direction_not_raw_majority(self):
        bridge = bridge_with_directions([1] * 9 + [-1] * 3)
        result = ab.resume_alignement_tradingview(
            {"tv_indicator_mtf": bridge},
            {"available": True, "confirmed": True, "direction": -1,
             "strategy": "DAY", "entry_timeframe": "M5"},
        )
        self.assertEqual(result["direction"], -1)
        self.assertEqual(result["count"], 3)
        self.assertTrue(result["plan_confirmed"])

    def test_evenements_pine_emits_safe_watch_message_without_entry_levels(self):
        bridge = bridge_with_directions([1] * 9 + [-1] * 3)
        market = {
            "require_tv_bridge": True,
            "tv_indicator_mtf": bridge,
            "dirs": [1] * 11,
            "sqzs": [0] * 11,
            "comp": 0,
            "m1": [],
            "b15": [],
            "atr": 0,
            "ret_dir": 0,
            "ret_conf": False,
            "sniper": None,
        }
        state = {}
        with patch.object(ab, "etat_marche_hb", return_value=("ouvert", None)), \
             patch.object(ab, "hb_etat_surveille", return_value={"d": 1, "n": 9, "comp": 0}), \
             patch.object(ab, "plan_indicateur", return_value={"available": False, "reason": "Pine WAIT"}):
            events = ab.evenements_pine(state, "BTC", market, {}, NOW)
        watch = [event for event in events if event["kind"] == "align_haut"]
        self.assertEqual(len(watch), 1)
        self.assertTrue(watch[0]["bridge_watch"])
        self.assertFalse(watch[0]["pine_confirmed"])
        text = "\n".join(ab.texte_pine(state, watch[0]))
        self.assertIn("PRÉALERTE MTF", text)
        self.assertIn("AUCUNE ENTRÉE", text)
        self.assertIn("plan principal sur 15 minutes non confirmé", text)
        self.assertNotIn("ENTRÉE PINE VALIDÉE", text)
        self.assertNotIn("Entry :", text)
        self.assertIn("dernière bougie terminée", state["fast_detail"]["BTC"])
        self.assertIn("M1", state["fast_detail"]["BTC"])
        self.assertIn("M3", state["fast_detail"]["BTC"])
        self.assertIn("M5", state["fast_detail"]["BTC"])


    def test_watch_alert_routes_to_market_channel_and_vip_fallback(self):
        message = ab.Msg("🟡 ALIGN FAST — BTC MTF WATCH\\n⏳ Plan M15 non confirmé. Aucun Entry/SL/TP.")
        message.marches = frozenset({"BTC"})
        message.fast_layer = True
        market_state = {"canal": "-100VIP", "canaux_marche": {"BTC": "-100BTC"}}
        vip_state = {"canal": "-100VIP", "canaux_marche": {}}
        self.assertEqual(ab.destinataires_message(market_state, [], message), ["-100BTC"])
        self.assertEqual(ab.destinataires_message(vip_state, [], message), ["-100VIP"])

    def test_fast_watch_authorization_is_scoped_to_configured_channel_and_no_levels(self):
        context = ab.TELEGRAM_PULL_CONTEXT
        names = ("fast_layer_channel_chat_id", "fast_layer_channel_markets")
        previous = {name: getattr(context, name, None) for name in names}
        existed = {name: hasattr(context, name) for name in names}
        context.fast_layer_channel_chat_id = "-100VIP"
        context.fast_layer_channel_markets = {"BTC"}
        safe_text = "🟡 ALIGN FAST — BTC MTF WATCH\\n⏳ Plan M15 non confirmé. Aucun Entry/SL/TP."
        with patch.object(ab, "TELEGRAM_PULL_MODE", True), patch.object(ab, "DERNIER_ETAT", {"canal": "-100VIP", "canaux_marche": {}}):
            self.assertTrue(ab._telegram_sortant_autorise(
                "sendMessage", {"chat_id": "-100VIP", "text": safe_text}
            ))
        with patch.object(ab, "TELEGRAM_PULL_MODE", True), patch.object(ab, "DERNIER_ETAT", {"canal": "-100VIP", "canaux_marche": {"BTC": "-100BTC"}}):
            self.assertFalse(ab._telegram_sortant_autorise(
                "sendMessage", {"chat_id": "-100VIP", "text": safe_text}
            ))
        with patch.object(ab, "TELEGRAM_PULL_MODE", True), patch.object(ab, "DERNIER_ETAT", {"canal": "-100VIP", "canaux_marche": {}}):
            self.assertFalse(ab._telegram_sortant_autorise(
                "sendMessage",
                {"chat_id": "-100VIP", "text": safe_text + "\\nEntry: 100.00 | SL: 99.00 | TP1: 102.00"},
            ))
        for name in names:
            if existed[name]:
                setattr(context, name, previous[name])
            else:
                try:
                    delattr(context, name)
                except AttributeError:
                    pass


    def test_diffuser_evenements_uses_fast_channel_for_market_and_vip_fallback(self):
        message_fr = ["🟡 ALIGN FAST — BTC PRÉALERTE MTF • LONG (9/12)",
                      "⏳ Plan Pine M15 non confirmé. Aucun Entry/SL/TP."]
        message_en = ["🟡 ALIGN FAST — BTC MTF WATCH • LONG (9/12)",
                      "⏳ Pine M15 plan not confirmed. No Entry/SL/TP."]
        cases = (
            ({"canal": "-100VIP", "canaux_marche": {"BTC": "-100BTC"}}, "-100BTC"),
            ({"canal": "-100VIP", "canaux_marche": {}}, "-100VIP"),
        )
        for state, expected_chat in cases:
            with self.subTest(expected_chat=expected_chat):
                with (
                    patch.object(ab, "TOKEN", "test-token"),
                    patch.object(ab, "_telegram_envoyer_fast_channel") as fast_send,
                    patch.object(ab, "_telegram_envoyer_coach_prealerte") as coach_send,
                ):
                    ab.diffuser_evenements(
                        state, [],
                        [({"BTC"}, message_fr, message_en, None, True)],
                    )
                fast_send.assert_called_once()
                self.assertEqual(fast_send.call_args.args[1], expected_chat)
                self.assertEqual(fast_send.call_args.args[3], {"BTC"})
                coach_send.assert_not_called()


    def test_confirmed_m15_plan_is_announced_even_when_mtf_count_does_not_change(self):
        bridge = bridge_with_directions([-1] * 8 + [0] * 4)
        market = {
            "require_tv_bridge": True,
            "tv_indicator_mtf": bridge,
            "dirs": [-1] * 11,
            "sqzs": [0] * 11,
            "comp": 0,
            "m1": [],
            "b15": [],
            "atr": 0,
            "ret_dir": 0,
            "ret_conf": False,
            "sniper": None,
        }
        state = {"al_mem": {"pine": {"BTC": {
            "n": 8, "d": -1, "comp": 0, "align_seuil": 8,
            "align_scope": "GLOBAL", "t_align": NOW - 30,
            "plan_confirmed": False,
        }}}}
        confirmed_plan = {
            "available": True, "confirmed": True, "direction": -1,
            "strategy": "DAY", "entry_timeframe": "M5", "triggered": False,
        }
        with (
            patch.object(ab, "etat_marche_hb", return_value=("ouvert", None)),
            patch.object(ab, "hb_etat_surveille", return_value={"d": -1, "n": 8, "comp": 0}),
            patch.object(ab, "plan_indicateur", return_value=confirmed_plan),
            patch.object(ab, "direction_confirmee_marche_live", return_value=-1),
            patch.object(ab, "trait_indicateur", return_value=None),
        ):
            events = ab.evenements_pine(state, "BTC", market, {}, NOW)
        notices = [event for event in events if event["kind"] == "align_haut"]
        self.assertEqual(len(notices), 1)
        self.assertTrue(notices[0]["plan_confirmation_event"])
        self.assertEqual(notices[0]["strategy"], "DAY")
        self.assertEqual(notices[0]["entry_timeframe"], "M5")
        text = "\n".join(ab.texte_pine(state, notices[0]))
        self.assertEqual(text.splitlines()[0], "🟠 BTC")
        self.assertIn("PLAN M15 CONFIRMÉ • PAS ENCORE D'ENTRÉE", text)
        self.assertEqual(text.count("BTC"), 1)
        self.assertIn("PLAN M15 CONFIRMÉ", text)
        self.assertIn("PAS ENCORE D'ENTRÉE", text)
        self.assertIn("clôture de la bougie déclencheuse M5 (bougie de cinq minutes)", text)
        self.assertIn("Une clôture seule n'autorise pas une entrée", state["fast_detail"]["BTC"])
        self.assertTrue(state["al_mem"]["pine"]["BTC"]["plan_confirmed"])
        state["canaux_marche"] = {"BTC": "-100BTC"}
        sent = []
        with patch.object(ab, "_envoi_sur", side_effect=lambda cid, **kw: sent.append((cid, kw)) or {"ok": True}):
            ab._telegram_envoyer_fast_channel(state, "-100BTC", text, {"BTC"})
        self.assertEqual(len(sent), 1)
        self.assertEqual(sent[0][0], "-100BTC")
        keyboard = json.loads(sent[0][1]["reply_markup"])
        self.assertEqual(keyboard["inline_keyboard"][0][0]["text"], "🧠 Savoir plus BTC")

    def test_grouped_mtf_watch_drops_repeated_timeframe_lines(self):
        line = "🟢 DERNIÈRES BOUGIES CLÔTURÉES ORIENTÉES SHORT (8) : M3, M5, M10"
        blocks = [
            ["🥇 GOLD", "🟡 SURVEILLANCE MTF", line, "⛔ AUCUNE ENTRÉE"],
            ["🥇 GOLD", "🟡 SURVEILLANCE MTF", line],
        ]
        grouped = ab.regrouper_alertes(blocks)
        self.assertEqual(grouped.count(line), 1)
        self.assertEqual(grouped.count("🥇 GOLD"), 1)



    def test_diffuser_evenements_blocks_identical_fast_watch_but_keeps_new_phase(self):
        state = {"canaux_marche": {"BTC": "-100BTC"}}
        watch = [
            "🟡 SURVEILLANCE MTF — BTC • PAS D'ENTRÉE",
            "⛔ AUCUNE ENTRÉE — plan Pine M15 non confirmé.",
            "🧭 Dernières bougies clôturées : baisse sur 8/12 unités.",
        ]
        setup = [
            "🟠 ALIGN FAST — BTC SETUP",
            "⛔ AUCUNE ENTRÉE — déclencheur non confirmé.",
            "🧭 Zone Pine M15 approchée.",
        ]
        sent = []
        with (
            patch.object(ab, "destinataires_message", return_value=["-100BTC"]),
            patch.object(ab, "_telegram_envoyer_fast_channel",
                         side_effect=lambda state, cid, text, markets: sent.append((cid, text, set(markets))) or {"ok": True}),
        ):
            ab.diffuser_evenements(state, set(), [({"BTC"}, watch, watch, None, True)])
            ab.diffuser_evenements(state, set(), [({"BTC"}, watch, watch, None, True)])
            ab.diffuser_evenements(state, set(), [({"BTC"}, setup, setup, None, True)])
        self.assertEqual(len(sent), 2)
        self.assertEqual(sent[0][0], "-100BTC")
        self.assertEqual(sent[0][2], {"BTC"})
        self.assertIn("SURVEILLANCE MTF", sent[0][1])
        self.assertIn("BTC SETUP", sent[1][1])
        self.assertFalse(ab.est_entree("\\n".join(watch)))

    def test_diffuser_evenements_blocks_identical_market_context_but_keeps_changed_levels(self):
        state = {"canaux_marche": {"GOLD": "-100GOLD"}}
        first = [
            "🥇 GOLD",
            "📍 Zone d'attente 3990.00–4010.00",
            "⏳ Attendre la clôture M5.",
        ]
        changed = [
            "🥇 GOLD",
            "📍 Zone d'attente 3992.00–4012.00",
            "⏳ Attendre la clôture M5.",
        ]
        sent = []
        with (
            patch.object(ab, "destinataires_message", return_value=["-100GOLD"]),
            patch.object(ab, "_telegram_envoyer_coach_prealerte",
                         side_effect=lambda state, cid, text, markets: sent.append((cid, text, set(markets))) or {"ok": True}),
        ):
            ab.diffuser_evenements(state, set(), [({"GOLD"}, first, first)])
            ab.diffuser_evenements(state, set(), [({"GOLD"}, first, first)])
            ab.diffuser_evenements(state, set(), [({"GOLD"}, changed, changed)])
        self.assertEqual(len(sent), 2)
        self.assertIn("3990.00–4010.00", sent[0][1])
        self.assertIn("3992.00–4012.00", sent[1][1])
        self.assertEqual(sent[0][2], {"GOLD"})

    def test_diffuser_evenements_delivers_first_copy_to_all_destinations_then_suppresses_next_cycle(self):
        state = {
            "canal": "-100VIP",
            "canaux_marche": {"BTC": "-100BTC"},
        }
        message = [
            "👀 ALIGN FAST — BTC • PAS D'ENTRÉE",
            "🧭 Dernières bougies terminées : baisse sur 8/12 unités.",
            "⏳ Surveillance seulement : attendre le plan M15.",
        ]
        delivered = []
        with (
            patch.object(ab, "destinataires_message", return_value=["-100BTC", "123456"]),
            patch.object(ab, "_telegram_envoyer_fast_channel",
                         side_effect=lambda state, cid, text, markets: delivered.append((cid, text)) or {"ok": True}),
            patch.object(ab, "_telegram_envoyer_coach_prealerte",
                         side_effect=lambda state, cid, text, markets: delivered.append((cid, text)) or {"ok": True}),
        ):
            ab.diffuser_evenements(state, set(), [({"BTC"}, message, message, None, True)])
            self.assertEqual({cid for cid, _ in delivered}, {"-100BTC", "123456"})
            self.assertEqual(len(delivered), 2)
            ab.diffuser_evenements(state, set(), [({"BTC"}, message, message, None, True)])
        self.assertEqual(len(delivered), 2)



    def test_diffuser_evenements_retries_failed_send_then_deduplicates_success(self):
        state = {"canaux_marche": {"BTC": "-100BTC"}}
        message = [
            "🟡 SURVEILLANCE MTF — BTC • PAS D'ENTRÉE",
            "⛔ AUCUNE ENTRÉE — plan Pine M15 non confirmé.",
        ]
        attempts = []
        def send(state, cid, text, markets):
            attempts.append((cid, text))
            return {"ok": False} if len(attempts) == 1 else {"ok": True}
        with (
            patch.object(ab, "destinataires_message", return_value=["-100BTC"]),
            patch.object(ab, "_telegram_envoyer_fast_channel", side_effect=send),
        ):
            ab.diffuser_evenements(state, set(), [({"BTC"}, message, message, None, True)])
            ab.diffuser_evenements(state, set(), [({"BTC"}, message, message, None, True)])
            ab.diffuser_evenements(state, set(), [({"BTC"}, message, message, None, True)])
        self.assertEqual(len(attempts), 2)
        self.assertEqual(attempts[0], attempts[1])



if __name__ == "__main__":
    unittest.main()
