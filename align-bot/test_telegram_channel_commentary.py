import unittest
import urllib.parse
from unittest.mock import patch

import align_bot as ab


class TelegramMarketChannelCommentaryTests(unittest.TestCase):
    def test_gold_local_mtf_summary_reports_actual_eleven_timeframe_distribution(self):
        summary = ab.resume_biais_mtf_local({"dirs": [1] * 8 + [-1] + [0] * 2})
        self.assertEqual(
            summary,
            "📊 Répartition locale ALIGN : LONG dominant • 8/11 haussières • 1 baissières • 2 neutres (pas un signal)",
        )

    def test_gold_local_mtf_summary_never_labels_h1_h4_alignment_as_eleven_timeframes(self):
        summary = ab.resume_biais_mtf_local({"dirs": [1] * 8})
        self.assertIn("données incomplètes", summary)
        self.assertNotIn("0/11", summary)

    @unittest.mock.patch.object(ab, "COMMENTAIRE_CANAL_ACTIF", True)      # mécanisme gardé, mais éteint en service
    def test_m15_commentary_reaches_only_its_configured_channel_in_pull_mode(self):
        state = {"canaux_marche": {"BTC": "-100btc"}}
        result = {"b15": [{"t": 1000}, {"t": 2000}]}

        with patch.object(ab, "TOKEN", "test-token"), \
             patch.object(ab, "TELEGRAM_PULL_MODE", True), \
             patch.object(ab, "DERNIER_ETAT", state), \
             patch.object(ab, "http_json", return_value={"ok": True, "result": {"message_id": 42}}) as request, \
             patch.object(ab, "texte_coach_live", return_value="🎙 COACH COMMENTATEUR\nℹ️ Info, pas une entrée"), \
             patch.object(ab, "boutons_chaine_marche", return_value=None):
            ab.notifier_canal_marche(state, "BTC", result, {})

        self.assertEqual(request.call_count, 1)
        self.assertEqual(state["canal_live"]["BTC"]["dernier_t"], 1000)
        self.assertIn("-100btc", str(request.call_args))

    def test_market_commentary_permission_rejects_wrong_channel_market_and_trade_levels(self):
        state = {"canaux_marche": {"BTC": "-100btc"}}
        old_chat = getattr(ab.TELEGRAM_PULL_CONTEXT, "market_commentary_chat_id", None)
        old_market = getattr(ab.TELEGRAM_PULL_CONTEXT, "market_commentary_market", None)
        with patch.object(ab, "TELEGRAM_PULL_MODE", True), patch.object(ab, "DERNIER_ETAT", state):
            ab.TELEGRAM_PULL_CONTEXT.market_commentary_chat_id = "-100btc"
            ab.TELEGRAM_PULL_CONTEXT.market_commentary_market = "BTC"
            try:
                self.assertTrue(ab._telegram_sortant_autorise(
                    "sendMessage", {"chat_id": "-100btc", "text": "🎙 BILAN 15 MIN — Info, pas une entrée"}
                ))
                self.assertFalse(ab._telegram_sortant_autorise(
                    "sendMessage", {"chat_id": "-100other", "text": "🎙 BILAN 15 MIN"}
                ))
                self.assertFalse(ab._telegram_sortant_autorise(
                    "sendMessage", {"chat_id": "-100btc", "text": "Entry 100 / SL 95 / TP 110"}
                ))
                ab.TELEGRAM_PULL_CONTEXT.market_commentary_market = "NASDAQ"
                self.assertFalse(ab._telegram_sortant_autorise(
                    "sendMessage", {"chat_id": "-100btc", "text": "🎙 BILAN 15 MIN"}
                ))
                ab.TELEGRAM_PULL_CONTEXT.market_commentary_market = "BTC"
                self.assertFalse(ab._telegram_sortant_autorise(
                    "sendPhoto", {"chat_id": "-100btc", "caption": "🎙 BILAN 15 MIN"}
                ))
            finally:
                ab.TELEGRAM_PULL_CONTEXT.market_commentary_chat_id = old_chat
                ab.TELEGRAM_PULL_CONTEXT.market_commentary_market = old_market

    def test_private_live_coach_commentary_reaches_only_opted_in_subscriber(self):
        state = {"coach_live": {"BTC": {"101": {"started_t": 1, "position_key": "1|100.0|99.0|102.0|104.0"}}}}
        result = {"m1": [{"t": 2000, "o": 100.0, "h": 101.0, "l": 99.0, "c": 100.5}]}

        with patch.object(ab, "TOKEN", "test-token"), \
             patch.object(ab, "TELEGRAM_PULL_MODE", True), \
             patch.object(ab, "DERNIER_ETAT", state), \
             patch.object(ab, "LANG_EN", {"101"}), \
             patch.object(ab, "http_json", return_value={"ok": True, "result": {"message_id": 43}}) as request, \
             patch.object(ab, "texte_coach_live_m1", return_value="🎙 COACH COMMENTATEUR\nℹ️ Info, pas une entrée"), \
             patch.object(ab, "markup_analyse", return_value=None), \
             patch.object(ab.time, "time", return_value=2060):
            ab.notifier_coach_live(state, "BTC", result, {"trade": {"d": 1, "e": 100.0, "sl": 99.0, "tp1": 102.0, "tp2": 104.0, "ouvert_t": 9e11}})

        self.assertEqual(request.call_count, 1)
        self.assertIn("101", str(request.call_args))
        sent_text = urllib.parse.parse_qs(request.call_args.args[1].decode())["text"][0]
        self.assertIn("LIVE COMMENTATOR", sent_text)
        self.assertNotIn("COACH COMMENTATEUR", sent_text)
        self.assertEqual(state["coach_live"]["BTC"]["101"]["dernier_m1_t"], 2000)

    def test_confirmed_private_position_message_is_fully_translated(self):
        trade = {
            "d": 1, "e": 100.0, "sl": 95.0, "tp1": 110.0, "tp2": 120.0,
            "sl_ut": "5 min",
        }
        french = (
            "🎯 POSITION ALIGN DÉTECTÉE — BTC\\n"
            + ab.resume_ordre(trade)
            + "\\n📍 Suivi actif : SL / passage à BE / TP."
            + "\\nℹ️ ALIGN ne transmet aucun ordre à ton broker."
        )
        english = ab.traduire(french)
        for expected in (
            "ALIGN POSITION DETECTED", "Entry 100", "chart 5 min", "(wick)",
            "Active tracking:", "move to BE", "does not send any orders to your broker",
        ):
            with self.subTest(expected=expected):
                self.assertIn(expected, english)
        for french_label in ("POSITION ALIGN DÉTECTÉE", "Entrée 100", "vue 5 min",
                             "mèche", "Suivi actif", "passage à BE", "ne transmet aucun ordre"):
            with self.subTest(french_label=french_label):
                self.assertNotIn(french_label, english)

    def test_private_coach_flash_commentary_is_fully_translated(self):
        market = {
            "m1": [
                {"o": 100.0, "c": 100.0},
                {"o": 100.0, "c": 99.0},
                {"o": 99.0, "c": 98.0},
                {"o": 98.0, "c": 98.0},
            ],
            "atr": 1.0,
            "confirme": 1,  # direction locale volontairement opposée au plan Pine
            "require_tv_bridge": True,
        }
        with patch.object(ab, "plan_indicateur", return_value={
                 "available": True, "confirmed": True, "direction": -1
             }):
            flash = ab.flash_commentateur("BTC", market, {})
        english = ab.traduire(flash)
        for expected in ("IT'S MOVING!", "Bearish move observed", "in 3 min",
                         "Move in line with confirmed Pine bias", "Waiting for the 15-min close"):
            with self.subTest(expected=expected):
                self.assertIn(expected, english)
        for french_label in ("ÇA BOUGE", "Les vendeurs accélèrent",
                             "Mouvement dans le sens du biais Pine confirmé", "J'attends la clôture"):
            with self.subTest(french_label=french_label):
                self.assertNotIn(french_label, english)

    def test_live_commentary_names_the_entry_timeframe_from_canonical_pine_plan(self):
        market = {
            "require_tv_bridge": True,
            "tv_indicator_mtf": {"snapshots": {"M15": {
                "fresh": True, "robotFresh": True,
                "robotV12": {"strategy": "DAY", "entryTimeframe": "M5"},
            }}},
            "m1": [{"c": 100.0}],
            "dirs_cloturees": [0] * 11,
            "dirs": [0] * 11,
            "rsis": [50] * 11,
        }
        candle = {"o": 100.0, "h": 101.0, "l": 99.0, "c": 100.5, "t": 2000}
        text = ab.texte_coach_live("BTC", candle, market, {}, public=True)
        self.assertIn("UT d'entrée : M5 (DAY)", text)
        self.assertIn("attendre la clôture M5", text)
        self.assertIn("Prochaine clôture M15 (bilan)", text)
        self.assertIn("Prochaine clôture M5 (validation entrée)", text)

    def test_live_commentary_does_not_invent_entry_timeframe_when_pine_strategy_is_missing(self):
        market = {
            "require_tv_bridge": True,
            "tv_indicator_mtf": {"snapshots": {"M15": {
                "fresh": True, "robotFresh": True,
                "robotV12": {"strategy": "", "entryTimeframe": ""},
            }}},
            "m1": [{"c": 100.0}],
            "dirs_cloturees": [1] * 8 + [-1] + [0] * 2,
            "dirs": [1] * 8 + [-1] + [0] * 2,
            "dirW": -1,
            "rsis": [50] * 11,
        }
        candle = {"o": 100.0, "h": 101.0, "l": 99.0, "c": 100.5, "t": 2000}
        text = ab.texte_coach_live("BTC", candle, market, {}, public=True)
        self.assertIn("Biais de contexte : LONG dominant • 8/11 haussières • 1 baissières • 2 neutres", text)
        self.assertIn("🌐 W1 contexte : ⬇️", text)
        self.assertIn("UT d'entrée : non définie par Pine", text)
        self.assertIn("aucune entrée autorisée", text)
        self.assertNotIn("🎯 Rôles :", text)
        self.assertNotIn("📊 UT clôturées : M1", text)
        self.assertNotIn("UT d'entrée : M1", text)
        self.assertNotIn("UT d'entrée : M5", text)


    def test_entry_timeframe_mapping_matches_each_supported_pine_strategy(self):
        for strategy, timeframe in (("SCALPING", "M1"), ("DAY", "M5"), ("SWING", "H1")):
            with self.subTest(strategy=strategy):
                market = {
                    "require_tv_bridge": True,
                    "tv_indicator_mtf": {"snapshots": {"M15": {
                        "fresh": True, "robotFresh": True,
                        "robotV12": {"strategy": strategy, "entryTimeframe": timeframe},
                    }}},
                }
                self.assertEqual(ab.unite_entree_pine(market), (strategy, timeframe))
                self.assertIn(f"UT d'entrée : {timeframe} ({strategy})", ab.ligne_ut_entree_pine(market))

        unsupported = {
            "require_tv_bridge": True,
            "tv_indicator_mtf": {"snapshots": {"M15": {
                "fresh": True, "robotFresh": True,
                "robotV12": {"strategy": "DAY", "entryTimeframe": "M2"},
            }}},
        }
        self.assertIsNone(ab.unite_entree_pine(unsupported))
        self.assertIn("UT d'entrée : non définie par Pine", ab.ligne_ut_entree_pine(unsupported))

    def test_flash_commentary_names_the_entry_timeframe_instead_of_only_m15(self):
        market = {
            "require_tv_bridge": True,
            "tv_indicator_mtf": {"snapshots": {"M15": {
                "fresh": True, "robotFresh": True,
                "robotV12": {"strategy": "DAY", "entryTimeframe": "M5"},
            }}},
            "m1": [
                {"o": 100.0, "c": 100.0},
                {"o": 100.0, "c": 99.0},
                {"o": 99.0, "c": 98.0},
                {"o": 98.0, "c": 97.0},
            ],
            "atr": 1.0,
            "dirs_cloturees": [0] * 11,
        }
        flash = ab.flash_commentateur("BTC", market, {})
        self.assertIn("clôture M5 (DAY)", flash)
        self.assertIn("UT d'entrée : M5 (DAY)", flash)
        self.assertNotIn("attendre la clôture M15", flash)


    def test_flash_wick_alert_is_explicitly_not_an_entry_and_names_m5_validation(self):
        market = {
            "require_tv_bridge": True,
            "tv_indicator_mtf": {"snapshots": {"M15": {
                "fresh": True, "robotFresh": True,
                "robotV12": {"strategy": "DAY", "entryTimeframe": "M5"},
            }}},
            "m1": [
                {"o": 100.0, "c": 100.0},
                {"o": 100.0, "c": 100.05},
                {"o": 100.05, "c": 100.1},
                {"o": 100.1, "c": 100.1},
            ],
            "b15": [{"o": 100.0, "h": 101.0, "l": 95.0, "c": 100.1}],
            "atr": 1.0,
            "dirs_cloturees": [-1] * 11,
        }
        flash = ab.flash_commentateur("BTC", market, {})
        self.assertIn("GROSSE MÈCHE BASSE", flash)
        self.assertIn("Rejet non confirmé : support non vérifié", flash)
        self.assertIn("aucun signal LONG avant confirmation du support", flash)
        self.assertIn("UT d'entrée : M5 (DAY)", flash)
        self.assertIn("clôture M5", flash)
        english = ab.traduire(flash)
        self.assertIn("no LONG signal before support confirmation", english)
        self.assertIn("Entry timeframe: M5 (DAY)", english)

    def test_flash_commentary_keeps_unconfirmed_pine_bias_separate_from_bearish_move(self):
        market = {
            "m1": [
                {"o": 100.0, "c": 100.0},
                {"o": 100.0, "c": 99.0},
                {"o": 99.0, "c": 98.0},
                {"o": 98.0, "c": 98.0},
            ],
            "atr": 1.0,
            "confirme": -1,  # biais local baissier, mais le plan Pine n'est pas confirmé
            "dirs_cloturees": [-1] * 11,
            "require_tv_bridge": True,
        }
        with patch.object(ab, "plan_indicateur", return_value={
                 "available": True, "confirmed": False, "direction": -1
             }):
            flash = ab.flash_commentateur("BTC", market, {})
        self.assertIn("Mouvement baissier observé", flash)
        self.assertIn("Biais Pine non confirmé — mouvement observé", flash)
        self.assertIn("Biais de contexte : SHORT dominant", flash)
        self.assertNotIn("Les vendeurs accélèrent", flash)
        self.assertNotIn("Clôtures vs biais Pine confirmé", flash)
        english = ab.traduire(flash)
        self.assertIn("Bearish move observed", english)
        self.assertIn("Pine bias unconfirmed — move observed", english)
        self.assertIn("Context bias: SHORT dominant", english)


    def test_private_coach_position_requires_exact_opt_in_and_confirmed_position_text(self):
        state = {"coach_live": {"BTC": {"101": {"started_t": 1, "position_key": "1|100.0|99.0|102.0|104.0"}}}}
        old_chat = getattr(ab.TELEGRAM_PULL_CONTEXT, "coach_commentary_chat_id", None)
        old_market = getattr(ab.TELEGRAM_PULL_CONTEXT, "coach_commentary_market", None)
        with patch.object(ab, "TELEGRAM_PULL_MODE", True), patch.object(ab, "DERNIER_ETAT", state):
            ab.TELEGRAM_PULL_CONTEXT.coach_commentary_chat_id = "101"
            ab.TELEGRAM_PULL_CONTEXT.coach_commentary_market = "BTC"
            try:
                position = "🎯 POSITION ALIGN DÉTECTÉE — BTC\nEntrée 100\nSL 95\nTP 110"
                self.assertTrue(ab._telegram_sortant_autorise(
                    "sendMessage", {"chat_id": "101", "text": position}
                ))
                self.assertFalse(ab._telegram_sortant_autorise(
                    "sendMessage", {"chat_id": "202", "text": position}
                ))
                self.assertFalse(ab._telegram_sortant_autorise(
                    "sendMessage", {"chat_id": "101", "text": "Entrée 100 / SL 95 / TP 110"}
                ))
                state["BTC"] = {"trade": {"d": 1, "e": 100, "sl": 95, "tp1": 110}}
                coach_summary = (
                    "🎙 COACH COMMENTATEUR\\n📂 Position : 🟢 LONG\\n"
                    "🟡 Entrée : 100\\n🔴 SL : 95\\n🔵 TP1 : 110"
                )
                self.assertTrue(ab._telegram_sortant_autorise(
                    "sendMessage", {"chat_id": "101", "text": coach_summary}
                ))
                state["BTC"]["trade"] = None
                self.assertFalse(ab._telegram_sortant_autorise(
                    "sendMessage", {"chat_id": "101", "text": coach_summary}
                ))
                self.assertFalse(ab._telegram_sortant_autorise(
                    "sendPhoto", {"chat_id": "101", "caption": "🎙 BILAN 15 MIN"}
                ))
                state["quiet"] = ["101"]
                self.assertFalse(ab._telegram_sortant_autorise(
                    "sendMessage", {"chat_id": "101", "text": "🎙 BILAN 15 MIN"}
                ))
            finally:
                ab.TELEGRAM_PULL_CONTEXT.coach_commentary_chat_id = old_chat
                ab.TELEGRAM_PULL_CONTEXT.coach_commentary_market = old_market

    def test_private_coach_helper_restores_temporary_permission_after_send(self):
        old_chat = getattr(ab.TELEGRAM_PULL_CONTEXT, "coach_commentary_chat_id", None)
        old_market = getattr(ab.TELEGRAM_PULL_CONTEXT, "coach_commentary_market", None)
        with patch.object(ab, "_envoi_sur", side_effect=lambda *a, **k: (
            getattr(ab.TELEGRAM_PULL_CONTEXT, "coach_commentary_chat_id", None),
            getattr(ab.TELEGRAM_PULL_CONTEXT, "coach_commentary_market", None),
        )) as send:
            result = ab._telegram_envoyer_commentaire_coach_prive(
                {"coach_live": {"GOLD": {"101": {"started_t": 1000}}}},
                "101", "GOLD", "Commentaire"
            )
        self.assertEqual(result, ("101", "GOLD"))
        send.assert_called_once()
        self.assertEqual(getattr(ab.TELEGRAM_PULL_CONTEXT, "coach_commentary_chat_id", None), old_chat)
        self.assertEqual(getattr(ab.TELEGRAM_PULL_CONTEXT, "coach_commentary_market", None), old_market)

    @unittest.mock.patch.object(ab, "COMMENTAIRE_CANAL_ACTIF", True)      # mécanisme gardé, mais éteint en service
    def test_commentary_helper_restores_temporary_permission_after_send(self):
        state = {"canaux_marche": {"GOLD": "-100gold"}}
        old_chat = getattr(ab.TELEGRAM_PULL_CONTEXT, "market_commentary_chat_id", None)
        old_market = getattr(ab.TELEGRAM_PULL_CONTEXT, "market_commentary_market", None)
        with patch.object(ab, "_envoi_sur", side_effect=lambda *a, **k: (
            getattr(ab.TELEGRAM_PULL_CONTEXT, "market_commentary_chat_id", None),
            getattr(ab.TELEGRAM_PULL_CONTEXT, "market_commentary_market", None),
        )) as send:
            result = ab._telegram_envoyer_commentaire_canal(state, "GOLD", "-100gold", "Commentaire")
        self.assertEqual(result, ("-100gold", "GOLD"))
        send.assert_called_once()
        self.assertEqual(getattr(ab.TELEGRAM_PULL_CONTEXT, "market_commentary_chat_id", None), old_chat)
        self.assertEqual(getattr(ab.TELEGRAM_PULL_CONTEXT, "market_commentary_market", None), old_market)


    def test_live_coach_commentary_and_activation_are_fully_translated(self):
        candle = {"o": 100.0, "h": 102.0, "l": 99.0, "c": 101.0, "t": 2000}
        market = {
            "m1": [{"c": 101.0}],
            "b15": [candle, {"o": 100.0, "h": 102.0, "l": 99.0, "c": 101.0, "t": 2000}],
            "confirme": 1,
            "dirs": [-1] * 11,  # valeurs live volontairement opposées : elles ne doivent pas être utilisées
            "dirs_cloturees": [1] * 11,
            "sqzs": [0] * 11,
            "tv_indicator_mtf": {"snapshots": {"M15": {
                "fresh": True, "robotFresh": True,
                "robotV12": {"strategy": "SCALPING", "entryTimeframe": "M1"},
            }}},
            "require_tv_bridge": True,
        }
        with patch.object(ab, "plan_indicateur", return_value={
                 "available": True, "confirmed": True, "direction": 1
             }), patch.object(ab, "prochaine_cloture_bougie", return_value=3000):
            french = ab.texte_coach_live("BTC", candle, market, {}, public=True)
        english = ab.traduire(french)
        for expected in (
            "LIVE COMMENTATOR", "LIVE", "15-MINUTE SUMMARY", "Information, not an entry",
            "M15 candle closed higher", "M15 body:", "Confirmed Pine bias:", "Timeframes:", "Vs confirmed Pine bias LONG", "W1 context:", "Roles:", "Next:",
        ):
            with self.subTest(expected=expected):
                self.assertIn(expected, english)
        for french_label in ("COACH COMMENTATEUR", "BILAN 15 MIN", "Bougie en hausse — M15 clôturée",
                             "Corps M15 :", "Biais Pine confirmé :", "Unités :", "Prochaine :"):
            with self.subTest(french_label=french_label):
                self.assertNotIn(french_label, english)

        activation = (
            "🎙 COACH COMMENTATEUR ACTIVÉ — BTC\n"
            "🔎 Surveillance continue : je cherche une configuration d'entrée confirmée, sans inventer de signal.\n"
            "🕯 Commentaire aux clôtures 15 min utiles ; aucune Entry/SL/TP sans confirmation Pine.\n"
            "📍 Dès qu'une position est ouverte par ALIGN, je poursuis son suivi.\n"
            "⏹ Pour arrêter : le bouton sous mes messages."
        )
        translated_activation = ab.traduire(activation)
        self.assertIn("LIVE COMMENTATOR ACTIVATED", translated_activation)
        self.assertNotIn("Surveillance continue", translated_activation)
        self.assertNotIn("Commentaire aux clôtures", translated_activation)


    def test_live_candle_direction_and_confirmed_pine_bias_are_separate(self):
        candle = {"o": 100.0, "h": 105.0, "l": 99.0, "c": 101.0, "t": 2000}
        market = {
            "m1": [{"c": 101.0}],
            "confirme": 1,  # direction locale volontairement opposée au plan Pine
            "dirs_cloturees": [-1] * 11,
            "sqzs": [0] * 11,
            "require_tv_bridge": True,
        }
        with patch.object(ab, "plan_indicateur", return_value={
                 "available": True, "confirmed": True, "direction": -1
             }), patch.object(ab, "prochaine_cloture_bougie", return_value=3000):
            french = ab.texte_coach_live("BTC", candle, market, {}, public=True)
        self.assertIn("Bougie en hausse — M15 clôturée", french)
        self.assertIn("Mèche haute : rejet des prix élevés, pression vendeuse possible", french)
        self.assertIn("Biais Pine confirmé : 🔴 baisse", french)
        self.assertIn("BTC (prix actuel)", french)
        self.assertIn("Corps M15 : +1", french)

        english = ab.traduire(french)
        self.assertIn("M15 candle closed higher", english)
        self.assertIn("Upper wick: higher prices rejected; possible selling pressure", english)
        self.assertIn("Confirmed Pine bias: 🔴 falling", english)
        self.assertIn("BTC (current price)", english)
        self.assertIn("M15 body: +1", english)
        self.assertIn("Vs biais Pine confirmé SHORT : 11/11 alignées", french)


    def test_live_coach_never_calls_local_direction_a_confirmed_pine_bias(self):
        candle = {"o": 100.0, "h": 102.0, "l": 99.0, "c": 101.0, "t": 2000}
        market = {
            "m1": [{"c": 101.0}],
            "confirme": -1,
            "dirs_cloturees": [-1] * 11,
            "sqzs": [0] * 11,
            "require_tv_bridge": True,
        }
        with patch.object(ab, "plan_indicateur", return_value={
                 "available": False, "confirmed": False, "reason": "plan Pine indisponible"
             }), patch.object(ab, "prochaine_cloture_bougie", return_value=3000):
            french = ab.texte_coach_live("BTC", candle, market, {}, public=True)
        self.assertIn("Biais Pine : non confirmé — attente", french)
        self.assertIn("Biais de contexte : SHORT dominant • 11/11 baissières", french)
        self.assertNotIn("Biais Pine confirmé :", french)
        self.assertNotIn("Vs biais Pine confirmé SHORT", french)
        english = ab.traduire(french)
        self.assertIn("Pine bias: unconfirmed — waiting", english)
        self.assertNotIn("Confirmed Pine bias:", english)


    def test_local_coach_bias_is_not_mislabeled_as_pine(self):
        candle = {"o": 100.0, "h": 102.0, "l": 99.0, "c": 101.0, "t": 2000}
        market = {
            "m1": [{"c": 101.0}],
            "confirme": -1,
            "dirs_cloturees": [-1] * 11,
            "sqzs": [0] * 11,
        }
        with patch.object(ab, "prochaine_cloture_bougie", return_value=3000):
            french = ab.texte_coach_live("BTC", candle, market, {}, public=True)
        self.assertIn("Biais local confirmé : 🔴 baisse", french)
        self.assertNotIn("Biais Pine confirmé :", french)
        self.assertIn("Confirmed local bias: 🔴 falling", ab.traduire(french))


    def test_live_coach_explains_wick_direction_and_uses_only_closed_mtf(self):
        cases = (
            (
                {"o": 100.0, "h": 105.0, "l": 99.0, "c": 101.0, "t": 2000},
                "👁 Mèche haute : rejet des prix élevés, pression vendeuse possible — rejet non confirmé sans résistance identifiée",
                "rejection unconfirmed without identified resistance",
            ),
            (
                {"o": 100.0, "h": 101.0, "l": 95.0, "c": 99.0, "t": 2000},
                "👁 Mèche basse : rejet des prix bas, pression acheteuse possible — rejet non confirmé sans support identifié",
                "rejection unconfirmed without identified support",
            ),
            (
                {"o": 100.0, "h": 104.0, "l": 96.0, "c": 100.0, "t": 2000},
                "👁 Mèches des deux côtés : indécision",
                "Wicks on both sides: indecision",
            ),
        )
        with patch.object(ab, "prochaine_cloture_bougie", return_value=3000):
            for candle, french_label, english_label in cases:
                market = {
                    "m1": [{"c": candle["c"]}],
                    "confirme": 0,
                    "dirs_cloturees": [1] * 8 + [-1] * 3,
                    "dirs": [-1] * 11,
                    "sqzs": [0] * 11,
                }
                french = ab.texte_coach_live("BTC", candle, market, {}, public=True)
                english = ab.traduire(french)
                with self.subTest(french_label=french_label):
                    self.assertIn(french_label, french)
                    self.assertIn(english_label, english)
                    self.assertIn("Biais de contexte : LONG dominant • 8/11", french)

            missing = {
                "m1": [{"c": 101.0}],
                "confirme": 0,
                "dirs": [1] * 11,
                "sqzs": [0] * 11,
            }
            unavailable = ab.texte_coach_live(
                "BTC", {"o": 100.0, "h": 101.0, "l": 99.0, "c": 100.5, "t": 2000},
                missing, {}, public=True
            )
            self.assertIn("UT clôturées : indisponibles", unavailable)
            self.assertIn("aucun biais LONG/SHORT déduit", unavailable)
            self.assertNotIn("11/11", unavailable)

    def test_pine_wait_status_uses_candidate_scores_without_authorizing_entry(self):
        cases = (
            ({"available": False, "signal": "WAIT", "long_score": 68, "short_score": 0},
             "biais candidat LONG", "Score candidat LONG : 68/100"),
            ({"available": False, "signal": "WAIT", "long_score": 0, "short_score": 74},
             "biais candidat SHORT", "Score candidat SHORT : 74/100"),
            ({"available": False, "signal": "WAIT", "long_score": 0, "short_score": 0},
             "aucun biais LONG/SHORT confirmé", "aucune configuration M15"),
        )
        for plan, expected_title, expected_reason in cases:
            title, reason = ab.statut_attente_pine(plan)
            with self.subTest(plan=plan):
                self.assertIn(expected_title, title)
                self.assertIn(expected_reason, reason)
                if "aucun biais" in title:
                    self.assertIn("Aucune entrée autorisée", reason)
                else:
                    self.assertIn("aucune entrée", reason.lower())

    def test_plan_indicateur_preserves_wait_signal_and_candidate_scores(self):
        market = {
            "tv_indicator_mtf": {
                "activeTimeframe": "M15",
                "snapshots": {
                    "M15": {
                        "fresh": True,
                        "robotFresh": True,
                        "robotV12": {
                            "signal": "WAIT",
                            "verdict": "À SURVEILLER : confirmation manquante",
                            "long_score": 0,
                            "short_score": 74,
                        },
                    }
                },
            }
        }
        plan = ab.plan_indicateur(market)
        self.assertIs(plan["available"], False)
        self.assertEqual(plan["signal"], "WAIT")
        self.assertEqual(plan["short_score"], 74)
        title, reason = ab.statut_attente_pine(plan)
        self.assertIn("biais candidat SHORT", title)
        self.assertIn("Score candidat SHORT : 74/100", reason)
        english = ab.traduire(title + "\n" + reason)
        self.assertIn("candidate SHORT bias", english)
        self.assertIn("No plan confirmed", english)

    def test_v25_retire_renvoie_vers_le_tableau_sans_aucun_niveau(self):
        title, reason = ab.statut_attente_pine({"available": False, "reason": "snapshot M15 périmé"})
        self.assertIn("ALIGN TABLEAU", title)
        self.assertNotIn("v25", title + reason)
        self.assertIn("Aucune entrée autorisée", reason)

    @patch.object(ab, "V25_RETIRE", False)
    def test_pine_wait_status_distinguishes_incomplete_data_and_confirmed_direction(self):
        title, reason = ab.statut_attente_pine({"available": False, "signal": "SHORT"})
        self.assertIn("signal SHORT", title)
        self.assertIn("Entrée bloquée", reason)

        title, reason = ab.statut_attente_pine({"available": False, "reason": "snapshot M15 périmé"})
        self.assertIn("données Pine v25 absentes ou périmées", title)
        self.assertIn("snapshot M15 périmé", reason)

        title, reason = ab.statut_attente_pine({"available": True, "confirmed": False, "direction": 1})
        self.assertIn("CONFIRMATION MTF PINE EN ATTENTE", title)
        self.assertIn("Configuration LONG M15 détectée.", reason)
        self.assertIn("Unité du plan : M15", reason)
        self.assertIn("Aucune entrée autorisée", reason)
        english = ab.traduire(title + "\\n" + reason)
        self.assertIn("LONG M15 setup detected", english)
        self.assertIn("Plan timeframe: M15", english)
        self.assertIn("No entry is authorized yet", english)


    def test_pine_wait_status_explains_strategy_entry_timeframe_and_closed_mtf_context(self):
        bridge = {"snapshots": {
            "M15": {"fresh": True, "robotFresh": True, "robotV12": {
                "signal": "WAIT", "strategy": "DAY", "entryTimeframe": "M5",
                "verdict": "À SURVEILLER : confirmation manquante",
                "long_score": 0, "short_score": 74,
            }},
            "M1": {"fresh": True, "direction": 0},
            "M5": {"fresh": True, "direction": 1},
            "H1": {"fresh": True, "direction": -1},
            "H4": {"fresh": True, "direction": -1},
        }}
        title, reason = ab.statut_attente_pine(
            {"available": False, "signal": "WAIT", "short_score": 74}, bridge
        )
        self.assertIn("biais candidat SHORT", title)
        self.assertIn("Unité du plan : M15", reason)
        self.assertIn("Unité de validation : M5 (DAY)", reason)
        self.assertIn("attendre la clôture M5", reason)
        self.assertIn("M1 NEUTRE", reason)
        self.assertIn("M5 HAUSSIER", reason)
        self.assertIn("H1 BAISSIER", reason)
        self.assertIn("H4 BAISSIER", reason)
        self.assertIn("Verdict Pine : À SURVEILLER : confirmation manquante", reason)
        self.assertIn("aucun Entry/SL/TP", reason)
        self.assertNotIn("M2", reason)
        english = ab.traduire(title + "\\n" + reason)
        self.assertIn("Validation timeframe: M5", english)
        self.assertIn("Closed Pine readings:", english)
        self.assertIn("Pine verdict: WATCH: confirmation missing", english)


    def test_pine_wait_status_does_not_use_stale_robot_strategy_or_entry_timeframe(self):
        bridge = {"snapshots": {"M15": {
            "fresh": False, "robotFresh": False,
            "robotV12": {"signal": "WAIT", "strategy": "DAY", "entryTimeframe": "M5"},
        }}}
        _, reason = ab.statut_attente_pine(
            {"available": False, "signal": "WAIT", "short_score": 50}, bridge
        )
        self.assertIn("Aucune unité de déclenchement définie par Pine", reason)
        self.assertNotIn("Unité de validation : M5", reason)

    def test_pine_wait_status_requires_retest_when_price_is_outside_the_zone(self):
        title, reason = ab.statut_attente_pine({
            "available": True, "confirmed": False, "direction": -1,
            "strategy": "DAY", "entry_timeframe": "M5",
            "triggered": False, "price_in_zone": False,
        })
        self.assertIn("CONFIRMATION MTF PINE EN ATTENTE", title)
        self.assertIn("Prix hors zone M15", reason)
        self.assertIn("retour dans la zone", reason)
        self.assertIn("clôture M5", reason)
        self.assertIn("Ne pas poursuivre le prix", reason)
        self.assertIn("Aucune entrée autorisée", reason)

    def test_pine_wait_status_does_not_invent_trigger_timeframe_without_strategy(self):
        title, reason = ab.statut_attente_pine(
            {"available": False, "signal": "WAIT", "short_score": 74},
            {"snapshots": {"M15": {"fresh": True, "robotFresh": True, "robotV12": {
                "signal": "WAIT", "strategy": "", "entryTimeframe": "",
            }}}}
        )
        self.assertIn("Aucune unité de déclenchement définie par Pine", reason)
        self.assertIn("M15", reason)
        self.assertNotIn("UT de validation : M1", reason)
        self.assertNotIn("UT de validation : M5", reason)

    def test_position_followup_allows_levels_only_for_exact_active_position_owner(self):
        position = {"fini": False, "e": 100.0, "sl": 95.0}
        trade = {"qui": {"101": position}}
        # Suivi manuel explicite : le membre est dans trade["qui"], même sans abonnement auto/radar.
        state = {"auto": {"BTC": []}, "bot_off": [], "BTC": {"trade": trade}}
        old = {
            "chat": getattr(ab.TELEGRAM_PULL_CONTEXT, "coach_commentary_chat_id", None),
            "market": getattr(ab.TELEGRAM_PULL_CONTEXT, "coach_commentary_market", None),
            "trade": getattr(ab.TELEGRAM_PULL_CONTEXT, "coach_position_trade", None),
            "position": getattr(ab.TELEGRAM_PULL_CONTEXT, "coach_position_record", None),
            "closure": getattr(ab.TELEGRAM_PULL_CONTEXT, "coach_position_closure", False),
        }
        with patch.object(ab, "TOKEN", "test-token"), \
             patch.object(ab, "TELEGRAM_PULL_MODE", True), \
             patch.object(ab, "DERNIER_ETAT", state), \
             patch.object(ab, "http_json", return_value={"ok": True, "result": {"message_id": 51}}) as request:
            result = ab._telegram_envoyer_commentaire_coach_prive(
                state, "101", "BTC", "⚠️ BTC\n🛑 Stop 95", trade=trade, position=position
            )
            self.assertTrue(result.get("ok"))
            self.assertEqual(request.call_count, 1)
            wrong_chat = ab._telegram_envoyer_commentaire_coach_prive(
                state, "202", "BTC", "⚠️ BTC\n🛑 Stop 95", trade=trade, position=position
            )
            other_trade = {"qui": {"101": position}}
            wrong_trade = ab._telegram_envoyer_commentaire_coach_prive(
                state, "101", "BTC", "⚠️ BTC\n🛑 Stop 95", trade=other_trade, position=position
            )
            self.assertTrue(wrong_chat.get("blocked_by_pull_mode"))
            self.assertTrue(wrong_trade.get("blocked_by_pull_mode"))
            state["bot_off"] = ["101"]
            stopped = ab._telegram_envoyer_commentaire_coach_prive(
                state, "101", "BTC", "⚠️ BTC\n🛑 Stop 95", trade=trade, position=position
            )
            state["bot_off"] = []
            state["quiet"] = ["101"]
            quiet = ab._telegram_envoyer_commentaire_coach_prive(
                state, "101", "BTC", "⚠️ BTC\n🛑 Stop 95", trade=trade, position=position
            )
            self.assertTrue(stopped.get("blocked_by_pull_mode"))
            self.assertTrue(quiet.get("blocked_by_pull_mode"))
        self.assertEqual(getattr(ab.TELEGRAM_PULL_CONTEXT, "coach_commentary_chat_id", None), old["chat"])
        self.assertEqual(getattr(ab.TELEGRAM_PULL_CONTEXT, "coach_commentary_market", None), old["market"])
        self.assertEqual(getattr(ab.TELEGRAM_PULL_CONTEXT, "coach_position_trade", None), old["trade"])
        self.assertEqual(getattr(ab.TELEGRAM_PULL_CONTEXT, "coach_position_record", None), old["position"])
        self.assertEqual(getattr(ab.TELEGRAM_PULL_CONTEXT, "coach_position_closure", False), old["closure"])

    def test_position_closure_is_allowed_once_for_the_exact_finished_trade_owner(self):
        position = {"fini": True, "e": 100.0, "sl": 95.0}
        trade = {"qui": {"101": position}}
        state = {"BTC": {"trade": trade}, "auto": {"BTC": []}, "bot_off": ["101"]}
        message = "🏁 CLÔTURE CONFIRMÉE — TP — BTC\nEntrée 100\nSortie confirmée 110"
        with patch.object(ab, "TOKEN", "test-token"), \
             patch.object(ab, "TELEGRAM_PULL_MODE", True), \
             patch.object(ab, "DERNIER_ETAT", state), \
             patch.object(ab, "http_json", return_value={"ok": True, "result": {"message_id": 52}}) as request:
            result = ab._telegram_envoyer_commentaire_coach_prive(
                state, "101", "BTC", message, trade=trade, position=position, fermeture=True
            )
            self.assertTrue(result.get("ok"))
            self.assertEqual(request.call_count, 1)
            denied_non_closure = ab._telegram_envoyer_commentaire_coach_prive(
                state, "101", "BTC", "Entrée 100 / SL 95 / TP 110",
                trade=trade, position=position, fermeture=True
            )
            state["quiet"] = ["101"]
            denied_quiet = ab._telegram_envoyer_commentaire_coach_prive(
                state, "101", "BTC", message, trade=trade, position=position, fermeture=True
            )
            self.assertTrue(denied_non_closure.get("blocked_by_pull_mode"))
            self.assertTrue(denied_quiet.get("blocked_by_pull_mode"))

    def test_candle_close_push_requires_exact_veille_cloture_opt_in(self):
        # Adel, 25/12 : « il doit commenter le marché lorsqu'on est en position ».
        # Le commentaire de clôture exige donc une position OUVERTE sur ce marché.
        state = {"veille_cloture": {"BTC": {"101": {"tf": "15m"}}},
                 "BTC": {"trade": {"qui": {"101": {"sens": 1}}}}}
        with patch.object(ab, "TOKEN", "test-token"), \
             patch.object(ab, "TELEGRAM_PULL_MODE", True), \
             patch.object(ab, "DERNIER_ETAT", state), \
             patch.object(ab, "coach_actif", return_value=True), \
             patch.object(ab, "marche_autorise", return_value=True), \
             patch.object(ab, "autorise", return_value=False), \
             patch.object(ab, "http_json", return_value={"ok": True, "result": {"message_id": 53}}) as request:
            ok = ab._telegram_envoyer_veille_cloture(state, "101", "BTC", "🕯 Clôture 15 min : biais inchangé")
            denied = ab._telegram_envoyer_veille_cloture(state, "101", "BTC", "Entry 100 / SL 95 / TP 110")
            wrong_user = ab._telegram_envoyer_veille_cloture(state, "202", "BTC", "🕯 Clôture 15 min : biais inchangé")
        self.assertTrue(ok.get("ok"))
        self.assertTrue(denied.get("blocked_by_pull_mode"))
        self.assertTrue(wrong_user.get("blocked_by_pull_mode"))
        self.assertEqual(request.call_count, 1)

    def test_candle_close_push_is_silent_without_open_position(self):
        """Adel, 25/12 : « ça ne sert à rien qu'il envoie des messages s'il n'y a pas de position ».
        Position fermée (TP ou SL tombé) : le commentateur se tait jusqu'à la prochaine entrée."""
        state = {"veille_cloture": {"BTC": {"101": {"tf": "15m"}}},
                 "BTC": {"trade": {"qui": {"101": {"sens": 1, "fini": True}}}}}
        with patch.object(ab, "TOKEN", "test-token"), \
             patch.object(ab, "TELEGRAM_PULL_MODE", True), \
             patch.object(ab, "DERNIER_ETAT", state), \
             patch.object(ab, "coach_actif", return_value=True), \
             patch.object(ab, "marche_autorise", return_value=True), \
             patch.object(ab, "autorise", return_value=False), \
             patch.object(ab, "http_json", return_value={"ok": True, "result": {"message_id": 53}}) as request:
            mute = ab._telegram_envoyer_veille_cloture(state, "101", "BTC", "🕯 Clôture 15 min : biais inchangé")
        self.assertTrue(mute.get("blocked_by_pull_mode"))
        self.assertEqual(request.call_count, 0)

    def test_radar_send_edit_delete_are_scoped_to_opted_in_user_and_exact_message(self):
        # Le RADAR est du commentaire : il exige lui aussi une position ouverte (Adel, 25/12).
        state = {"radar_mem": {"101": {"mid": 42}},
                 "BTC": {"trade": {"qui": {"101": {"sens": 1}}}}}
        with patch.object(ab, "TOKEN", "test-token"), \
             patch.object(ab, "TELEGRAM_PULL_MODE", True), \
             patch.object(ab, "DERNIER_ETAT", state), \
             patch.object(ab, "coach_actif", side_effect=lambda etat, cid, m: str(cid) == "101" and m == "BTC"), \
             patch.object(ab, "autorise", return_value=False), \
             patch.object(ab, "http_json", return_value={"ok": True, "result": {"message_id": 54}}) as request:
            sent = ab._telegram_envoyer_radar(state, "101", "sendMessage", text="📡 RADAR BTC — proche, alignement pas encore atteint")
            denied_levels = ab._telegram_envoyer_radar(state, "101", "sendMessage", text="Entry 100 / SL 95 / TP 110")
            edited = ab._telegram_envoyer_radar(state, "101", "editMessageText", message_id=42, text="📡 RADAR BTC — mise à jour")
            deleted = ab._telegram_envoyer_radar(state, "101", "deleteMessage", message_id=42)
            denied_wrong_id = ab._telegram_envoyer_radar(state, "101", "editMessageText", message_id=99, text="📡 RADAR BTC")
            denied_other_chat = ab._telegram_envoyer_radar(state, "202", "sendMessage", text="📡 RADAR BTC")
        self.assertTrue(sent.get("ok"))
        self.assertTrue(denied_levels.get("blocked_by_pull_mode"))
        self.assertTrue(edited.get("ok"))
        self.assertTrue(deleted.get("ok"))
        self.assertTrue(denied_wrong_id.get("blocked_by_pull_mode"))
        self.assertTrue(denied_other_chat.get("blocked_by_pull_mode"))
        self.assertEqual(request.call_count, 3)



    def test_jauge_private_position_vip_channel_and_exact_message_scope(self):
        position = {"fini": False, "sl": 95.0}
        cle = {"jauge": {}, "trade": {"qui": {"101": position}}}
        state = {"BTC": cle, "canal": "-100", "auto": {"BTC": ["101", "202"]}}
        with patch.object(ab, "TOKEN", "test-token"), \
             patch.object(ab, "TELEGRAM_PULL_MODE", True), \
             patch.object(ab, "DERNIER_ETAT", state), \
             patch.object(ab, "coach_actif", side_effect=lambda etat, cid, m: str(cid) in {"101", "202"} and m == "BTC"), \
             patch.object(ab, "marche_autorise", side_effect=lambda etat, cid, m: str(cid) in {"101", "202"} and m == "BTC"), \
             patch.object(ab, "autorise", return_value=False), \
             patch.object(ab, "http_json", return_value={"ok": True, "result": {"message_id": 61}}) as request:
            private_position = ab._telegram_envoyer_jauge(
                state, "BTC", "101", cle, "sendMessage",
                text="📊 BTC\n🎯 TP1 110\n🛑 Ton stop 95", disable_notification="true"
            )
            cle["jauge"]["101"] = 61
            edited = ab._telegram_envoyer_jauge(
                state, "BTC", "101", cle, "editMessageText", message_id=61,
                text="📊 BTC\n🎯 TP1 110\n🛑 Ton stop 95"
            )
            wrong_id = ab._telegram_envoyer_jauge(
                state, "BTC", "101", cle, "editMessageText", message_id=62, text="📊 BTC mise à jour"
            )
            non_vip_levels = ab._telegram_envoyer_jauge(
                state, "BTC", "202", cle, "sendMessage", text="📊 BTC\n🎯 TP1 110\n🛑 SL 95"
            )
            vip_channel = ab._telegram_envoyer_jauge(
                state, "BTC", "-100", cle, "sendMessage", text="📊 BTC\n🎯 TP1 110"
            )
            cleanup = ab._telegram_envoyer_jauge(
                state, "BTC", "101", cle, "deleteMessage", nettoyage=True, message_id=61
            )
            other_chat = ab._telegram_envoyer_jauge(
                state, "BTC", "303", cle, "sendMessage", text="📊 BTC prochaine position"
            )
        self.assertTrue(private_position.get("ok"))
        self.assertTrue(edited.get("ok"))
        self.assertTrue(wrong_id.get("blocked_by_pull_mode"))
        self.assertTrue(non_vip_levels.get("blocked_by_pull_mode"))
        self.assertTrue(vip_channel.get("ok"))
        self.assertTrue(cleanup.get("ok"))
        self.assertTrue(other_chat.get("blocked_by_pull_mode"))
        self.assertEqual(request.call_count, 4)

    def test_maj_jauge_uses_scoped_helper_and_does_not_mark_failed_edit_as_sent(self):
        cle = {"jauge": {}, "jauge_txt": {}, "jauge_t": {}}
        state = {"BTC": cle}
        with patch.object(ab, "marche_autorise", return_value=True), \
             patch.object(ab, "coach_actif", return_value=True), \
             patch.object(ab, "en_position", return_value=False), \
             patch.object(ab, "jauge", return_value="📊 BTC — zone en préparation"), \
             patch.object(ab.time, "time", return_value=1000), \
             patch.object(ab, "_telegram_envoyer_jauge", side_effect=[
                 {"ok": True, "result": {"message_id": 71}},
                 {"ok": False, "blocked_by_pull_mode": True},
             ]) as send:
            ab.maj_jauge(state, "BTC", {}, cle, {"101"})
            self.assertEqual(cle["jauge"].get("101"), 71)
            cle["jauge_txt"]["101"] = "ancienne jauge"
            cle["jauge_t"]["101"] = 0
            ab.maj_jauge(state, "BTC", {}, cle, {"101"})
        self.assertEqual(send.call_count, 2)
        self.assertEqual(send.call_args_list[0].args[:5], (state, "BTC", "101", cle, "sendMessage"))
        self.assertEqual(send.call_args_list[1].args[:5], (state, "BTC", "101", cle, "editMessageText"))
        self.assertEqual(cle["jauge_txt"]["101"], "ancienne jauge")
        self.assertEqual(cle["jauge_t"]["101"], 0)

    def test_jauge_operation_success_handles_telegram_noop_and_missing_message(self):
        self.assertTrue(ab._telegram_jauge_operation_ok({"ok": True}, "editMessageText"))
        self.assertTrue(ab._telegram_jauge_operation_ok({"ok": False, "description": "message is not modified"}, "editMessageText"))
        self.assertTrue(ab._telegram_jauge_operation_ok({"ok": False, "description": "message to delete not found"}, "deleteMessage"))
        self.assertFalse(ab._telegram_jauge_operation_ok({"ok": False, "blocked_by_pull_mode": True}, "editMessageText"))
        import inspect
        source = inspect.getsource(ab.maj_jauge)
        self.assertIn("_telegram_envoyer_jauge", source)
        self.assertNotIn("telegram(", source)



if __name__ == "__main__":
    unittest.main()


class BattementDeCoeurChaineTests(unittest.TestCase):
    """Adel, 25 decembre : savoir si la chaine est vivante, sans aucun signal dedans."""

    def setUp(self):
        self._sauve = {k: dict(v) for k, v in ab.CHAINE.items()}
        self._bat = dict(ab._BATTEMENT)
        self._pull = ab.TELEGRAM_PULL_MODE
        self._dernier = ab.DERNIER_ETAT
        ab.CHAINE["lu"].clear()
        ab.CHAINE["recu"].clear()

    def tearDown(self):
        for k, v in self._sauve.items():
            ab.CHAINE[k].clear()
            ab.CHAINE[k].update(v)
        ab._BATTEMENT.clear()
        ab._BATTEMENT.update(self._bat)
        ab.TELEGRAM_PULL_MODE = self._pull
        ab.DERNIER_ETAT = self._dernier

    def _tout_frais(self, t):
        for marche in ab.MARCHES:
            ab.CHAINE["lu"][marche] = t
            ab.CHAINE["recu"][marche] = t

    def test_relais_injoignable_est_signale_marche_par_marche(self):
        with patch.object(ab, "cme_ouvert", return_value=True):
            texte = ab.texte_battement(1000.0)
        self.assertIn("QUELQUE CHOSE CLOCHE", texte)
        for marche in ab.MARCHES:
            self.assertIn(marche, texte)

    def test_chaine_vivante_quand_chaque_marche_a_recu_recemment(self):
        self._tout_frais(1000.0 - 60)
        with patch.object(ab, "cme_ouvert", return_value=True):
            texte = ab.texte_battement(1000.0)
        self.assertIn("CHAINE OK", texte)
        self.assertNotIn("CLOCHE", texte)

    def test_marche_calme_au_demarrage_n_est_pas_une_panne(self):
        """Le relais repond mais rien n'est tombe : ce n'est pas un probleme."""
        ab._BATTEMENT["demarrage"] = 1000.0
        for marche in ab.MARCHES:
            ab.CHAINE["lu"][marche] = 1000.0
        with patch.object(ab, "cme_ouvert", return_value=True):
            texte = ab.texte_battement(1000.0 + 60)
        self.assertIn("CHAINE OK", texte)
        self.assertIn("rien a signaler", texte)

    def test_or_hors_seance_n_est_jamais_annonce_en_panne(self):
        """Le robot n'interroge pas l'or hors seance : l'annoncer serait du bruit."""
        ab.CHAINE["lu"]["BTC"] = 1000.0
        ab.CHAINE["recu"]["BTC"] = 1000.0
        with patch.object(ab, "cme_ouvert", return_value=False):
            texte = ab.texte_battement(1000.0)
        for marche in ab.MARCHES:
            if marche != "BTC":
                self.assertIn("hors seance", texte)
        self.assertNotIn("CLOCHE", texte)

    def test_silence_trop_long_est_signale_sans_etre_confondu_avec_une_panne(self):
        self._tout_frais(1000.0)
        for marche in ab.MARCHES:
            ab.CHAINE["recu"][marche] = 1000.0 - ab.BATTEMENT_MUET_S - 1
        with patch.object(ab, "cme_ouvert", return_value=True):
            texte = ab.texte_battement(1000.0)
        self.assertIn("silence inhabituel", texte)
        self.assertNotIn("ne joint pas le relais", texte)

    def test_aucun_mot_de_trading_dans_aucun_des_etats(self):
        """Verrou elargi : les QUATRE etats, pas seulement celui qui va bien.
        Un mot comme « long » declencherait en plus la clause de risque."""
        etats = []
        with patch.object(ab, "cme_ouvert", return_value=True):
            etats.append(ab.texte_battement(1000.0))
            for marche in ab.MARCHES:
                ab.CHAINE["lu"][marche] = 1000.0
            etats.append(ab.texte_battement(1000.0))
            for marche in ab.MARCHES:
                ab.CHAINE["recu"][marche] = 1000.0 - ab.BATTEMENT_MUET_S - 1
            etats.append(ab.texte_battement(1000.0))
            self._tout_frais(1000.0)
            etats.append(ab.texte_battement(1000.0))
        self.assertEqual(len(etats), 4)
        for texte in etats:
            self.assertTrue(texte.strip(), "un etat ne doit jamais etre vide")
            self.assertIsNone(ab._MOTS_TRADING.search(texte), texte)
            self.assertEqual(ab.avec_risque(texte), texte,
                             "le battement ne doit pas declencher la clause de risque")

    def test_le_message_part_vraiment_meme_en_mode_pull(self):
        """Le defaut qui avait echappe a toute la suite : en production le mode
        pull avalait le battement en silence, et le robot se croyait en train de veiller."""
        etat = {"proprio": ["42"]}
        ab.DERNIER_ETAT = etat
        self._tout_frais(1000.0)
        for mode in (False, True):
            ab.TELEGRAM_PULL_MODE = mode
            ab._BATTEMENT.update(t=0.0, essai=0.0, demarrage=0.0)
            appels = []
            with patch.object(ab, "cme_ouvert", return_value=True), \
                 patch.object(ab, "http_json", side_effect=lambda *a, **k: (appels.append(1), {"ok": True})[1]):
                envoyes = ab.diffuser_battement(etat, 99999.0)
            self.assertEqual(envoyes, 1, f"mode pull={mode}")
            self.assertEqual(len(appels), 1, f"aucun appel HTTP reel en mode pull={mode}")

    def test_telegram_en_panne_ne_fait_pas_taire_le_battement_une_heure(self):
        """Une panne Telegram est justement ce que ce message doit reveler."""
        etat = {"proprio": ["42"]}
        ab.DERNIER_ETAT = etat
        ab.TELEGRAM_PULL_MODE = True
        self._tout_frais(1000.0)
        ab._BATTEMENT.update(t=0.0, essai=0.0, demarrage=0.0)
        with patch.object(ab, "cme_ouvert", return_value=True):
            with patch.object(ab, "http_json", return_value={"ok": False}):
                self.assertEqual(ab.diffuser_battement(etat, 10000.0), 0)
            with patch.object(ab, "http_json", return_value={"ok": True}):
                self.assertEqual(ab.diffuser_battement(etat, 10000.0 + 60), 0)
                self.assertEqual(ab.diffuser_battement(etat, 10000.0 + ab.BATTEMENT_RETENTE_S + 1), 1)

    def test_une_seule_diffusion_par_periode(self):
        etat = {"proprio": ["42"]}
        ab.DERNIER_ETAT = etat
        ab.TELEGRAM_PULL_MODE = False
        self._tout_frais(1000.0)
        ab._BATTEMENT.update(t=0.0, essai=0.0, demarrage=0.0)
        with patch.object(ab, "cme_ouvert", return_value=True), \
             patch.object(ab, "_envoi_sur", return_value={"ok": True}), \
             patch.object(ab, "http_json", return_value={"ok": True}):
            self.assertEqual(ab.diffuser_battement(etat, 10000.0), 1)
            self.assertEqual(ab.diffuser_battement(etat, 10000.0 + 60), 0)
