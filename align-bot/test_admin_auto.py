"""Le panneau Telegram doit séparer le bot de signaux des plateformes broker payantes."""
import json, os, sys, unittest
from unittest.mock import patch
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import align_bot as ab


class ExternalPlatformsPaused(unittest.TestCase):
    def test_admin_panel_clears_legacy_switches_and_exposes_no_enable_buttons(self):
        etat = {"auto_marches": {"BTC": True, "GOLD": True}}
        sent = []
        with patch.object(ab, "_envoi_sur", side_effect=lambda c, **kw: sent.append(kw)):
            ab.commande_auto(etat, 7, "/auto_go")
            ab.commande_auto(etat, 7, "/auto_btc")
        self.assertEqual(etat["auto_marches"], {"BTC": False, "GOLD": False})
        self.assertEqual(len(sent), 2)
        for msg in sent:
            self.assertIn("PLATEFORMES EXTERNES : EN PAUSE", msg["text"])
            self.assertIn("bot Telegram ALIGN reste indépendant", msg["text"])
            self.assertNotIn("reply_markup", msg)

    def test_owner_menu_labels_external_platforms_paused_and_non_owner_has_no_admin_button(self):
        sent = []
        with patch.object(ab, "_envoi_sur", side_effect=lambda c, **kw: sent.append(kw)), \
             patch.object(ab, "proprio", return_value=[7]), \
             patch.object(ab, "vue_gratuite", return_value=False):
            ab.menu_bot({}, 7)
            ab.menu_bot({}, 8)
        self.assertEqual(len(sent), 3)  # panneau pause + menu propriétaire + menu membre
        self.assertIn("PLATEFORMES EXTERNES : EN PAUSE", sent[0]["text"])
        owner_callbacks = [b.get("callback_data") for row in json.loads(sent[1]["reply_markup"])["inline_keyboard"] for b in row]
        member_callbacks = [b.get("callback_data") for row in json.loads(sent[2]["reply_markup"])["inline_keyboard"] for b in row]
        self.assertIn("autoadm:menu", owner_callbacks)
        self.assertNotIn("autoadm:menu", member_callbacks)
        self.assertIn("🏦 Plateformes externes : EN PAUSE",
                      [b.get("text", "") for row in json.loads(sent[2]["reply_markup"])["inline_keyboard"] for b in row])

    def test_platform_menu_is_read_only_and_does_not_offer_broker_choices(self):
        sent = []
        state = {"plateforme": {"7": "topstep"}}
        with patch.object(ab, "_envoi_sur", side_effect=lambda c, **kw: sent.append(kw)):
            self.assertEqual(ab.plateforme(state, 7), "tv")
            ab.menu_plateforme(state, 7)
            ab.regler_plateforme(state, 7, "topstep")
        self.assertEqual(state["plateforme"]["7"], "topstep")  # préférence historique conservée, mais ignorée
        self.assertEqual(len(sent), 2)
        self.assertIn("EN PAUSE", sent[0]["text"])
        self.assertNotIn("reply_markup", sent[0])
        self.assertIn("désactivées", sent[1]["text"])

    def test_signal_entry_never_calls_external_broker_adapters(self):
        with patch.object(ab, "auto_trade") as funded, patch.object(ab, "topstep_trade") as topstep:
            ab.auto_entree({}, "BTC", {"d": 1, "e": 100, "sl": 95, "tp1": 110})
        funded.executer.assert_not_called()
        topstep.executer.assert_not_called()

    def test_topstep_schedule_never_queries_or_manages_external_account(self):
        with patch.object(ab, "topstep_trade") as topstep, patch.object(ab, "auto_trade") as funded:
            ab.topstep_horaires({})
        topstep.annonces.assert_not_called()
        topstep.phase.assert_not_called()
        topstep.tout_fermer.assert_not_called()
        topstep.gerer.assert_not_called()
        funded.gerer_deploiement.assert_not_called()
        funded.gerer.assert_not_called()

    def test_topstep_price_and_long_duration_platform_messages_are_suppressed(self):
        with patch.object(ab, "topstep_trade") as topstep, patch.object(ab, "_envoi_sur") as send:
            self.assertEqual(ab.prix_topstep_inscrits({}, "BTC", {"e": 1}, 1), 0)
            self.assertFalse(ab.message_longue_duree({}, "BTC", {"e": 1, "tp1": 2}, {"m1": []}))
        topstep.prix_futures.assert_not_called()
        send.assert_not_called()


if __name__ == "__main__":
    unittest.main()
