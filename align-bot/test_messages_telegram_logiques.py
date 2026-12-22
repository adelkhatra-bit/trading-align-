"""22 déc. 2026 : pas d'entrée annoncée à un prix dépassé, zone du passé citée, « ça monte fort » moins bavard."""
import os
import tempfile
import unittest

import align_bot
import align_fast_detector
import align_zones_stops


class MessagesLogiquesTests(unittest.TestCase):
    def test_entree_depassee_cas_btc_du_22_decembre(self):
        self.assertTrue(align_bot.entree_depassee(45476.38, 45744.49, -1, 45275.38))
        self.assertFalse(align_bot.entree_depassee(45476.38, 45744.49, -1, 45460.0))
        self.assertFalse(align_bot.entree_depassee(45476.38, 45744.49, -1, 45600.0))
        self.assertTrue(align_bot.entree_depassee(100.0, 90.0, 1, 103.0))
        self.assertFalse(align_bot.entree_depassee(100.0, 90.0, 1, None))

    def test_message_n_entre_pas(self):
        ev = dict(kind="attendre_retour", m="BTC", ic="🟠", d=-1, entree="45476.38", sl="45744.49", tp1="43785.16")
        fr = align_bot.texte_pine({}, ev)
        en = align_bot.texte_pine({}, ev, True)
        texte = "\n".join(fr) if isinstance(fr, list) else fr
        self.assertIn("N'ENTRE PAS", texte)
        self.assertIn("45476.38", texte)
        self.assertFalse(align_bot.est_entree(texte))
        self.assertIn("DON'T ENTER", "\n".join(en) if isinstance(en, list) else en)

    def test_zone_du_passe_dans_le_sens_du_mouvement(self):
        with tempfile.TemporaryDirectory() as d:
            chemin = os.path.join(d, "z_{}.json")
            align_zones_stops.enregistrer_graphique(
                {"symbol": "XAUUSD", "zones": [[3575.13, 3577.07, 2, 1], [3587.91, 3594.94, 3, -1]]},
                maintenant=1000, chemin=chemin)
            bas = align_bot.ligne_zone_passee("GOLD", 3581, -1, maintenant=1001, chemin=chemin)
            self.assertIn("3575.13 – 3577.07", bas)
            self.assertIn("rebond possible", bas)
            haut = align_bot.ligne_zone_passee("GOLD", 3581, 1, maintenant=1001, chemin=chemin)
            self.assertIn("3587.91", haut)
            self.assertEqual("", align_bot.ligne_zone_passee("GOLD", 3581, 0, maintenant=1001, chemin=chemin))

    def test_seuils_de_mouvement_fort(self):
        self.assertEqual(0.25, align_fast_detector.MARKET_ACTIVITY_THRESHOLDS_PCT["BTCUSD"])
        self.assertEqual(0.20, align_fast_detector.MARKET_ACTIVITY_THRESHOLDS_PCT["XAUUSD"])


if __name__ == "__main__":
    unittest.main()
