import json
import unittest
from unittest.mock import patch

import align_bot as ab


def trade(d):
    return {"d": d, "e": 100.0, "sl": 95.0 if d == 1 else 105.0,
            "tp1": 110.0 if d == 1 else 90.0, "tp2": 120.0 if d == 1 else 80.0,
            "za": 99.0, "zb": 101.0}


class EntreeSavoirPlusTests(unittest.TestCase):
    def setUp(self):
        self.etat = {}
        patch.dict(ab._ETAT_COURANT, {"etat": self.etat}).start()
        self.addCleanup(patch.stopall)

    def test_entry_buttons_start_with_savoir_plus_then_follow_position(self):
        for d in (1, -1):
            rows = json.loads(ab.boutons_entree("BTC", trade(d), signal="retest puis clôture M5"))["inline_keyboard"]
            self.assertEqual(rows[0][0]["text"], "🧠 Savoir plus BTC")
            self.assertIn("?start=ecran_btc_", rows[0][0]["url"])
            self.assertEqual(rows[1][0]["callback_data"], "in:BTC")

    def test_detail_explains_why_and_how_far_the_entry_stays_possible(self):
        ab.boutons_entree("BTC", trade(1), signal="retest puis clôture M5")
        fr = next(iter(self.etat["details_msg"].values()))["fr"]
        self.assertIn("POURQUOI ENTRER", fr)
        self.assertIn("retest puis clôture M5", fr)
        self.assertIn("Tu peux encore entrer jusqu'à 101", fr)
        self.assertIn("TROP TARD", fr)
        self.assertIn("SL", fr)
        self.assertIn("aucune exécution automatique", fr)

    def test_limit_matches_the_late_entry_guard_for_long_and_short(self):
        for d in (1, -1):
            tr = trade(d)
            lim = ab.limite_entree_encore_possible(tr)
            self.assertIn("ENTRÉE ENCORE POSSIBLE", ab.statut_position(tr, lim))
            self.assertNotIn("ENTRÉE ENCORE POSSIBLE", ab.statut_position(tr, lim + d * 0.5))

    def test_reminder_detail_gives_current_price_and_rr_if_entering_now(self):
        ab.boutons_entree("BTC", trade(1), prix=100.8, rappel=True)
        fr = next(iter(self.etat["details_msg"].values()))["fr"]
        self.assertIn("TU PEUX ENCORE ENTRER", fr)
        self.assertIn("Prix actuel : 100,80", fr)
        self.assertIn("R:R si tu entres maintenant : 1:1,6", fr)

    def test_buttons_fall_back_to_plain_follow_button_without_state(self):
        with patch.dict(ab._ETAT_COURANT, {"etat": None}):
            self.assertEqual(json.loads(ab.boutons_entree("BTC", trade(1))), json.loads(ab.boutons("BTC")))

    def test_vip_channel_keeps_its_buttons_and_gains_savoir_plus(self):
        clavier = ab.boutons_entree("BTC", trade(1))
        merged = json.loads(ab._avec_savoir_plus(json.dumps({"inline_keyboard": [[{"text": "📍 Je prends cette position", "url": "https://t.me/x"}]]}), clavier))
        self.assertEqual(merged["inline_keyboard"][0][0]["text"], "🧠 Savoir plus BTC")
        self.assertEqual(merged["inline_keyboard"][1][0]["text"], "📍 Je prends cette position")
        # sans bouton Savoir plus : les boutons de la chaîne ne changent pas
        brut = json.dumps({"inline_keyboard": [[{"text": "a", "url": "https://t.me/x"}]]})
        self.assertEqual(ab._avec_savoir_plus(brut, ab.boutons("BTC")), brut)

    def test_english_button_is_translated(self):
        self.assertIn("Learn more", ab.traduire("🧠 Savoir plus BTC"))


if __name__ == "__main__":
    unittest.main()
