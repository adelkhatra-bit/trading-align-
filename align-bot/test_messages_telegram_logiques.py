"""22 déc. 2026 : pas d'entrée annoncée à un prix dépassé, zone du passé citée, « ça monte fort » moins bavard."""
import os
import tempfile
import unittest
from unittest.mock import patch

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


class EssaiDeZoneTests(unittest.TestCase):
    def test_signal_du_graphique_avec_topstep_et_une_seule_fois(self):
        with tempfile.TemporaryDirectory() as d:
            chemin = os.path.join(d, "z_{}.json")
            align_zones_stops.enregistrer_graphique(
                {"symbol": "XAUUSD", "ecart_topstep": 15.9, "signal": [-1, 3578.33, 3588.05],
                 "zones": [[3585.79, 3590.18, 5, -1]]}, maintenant=1000, chemin=chemin)
            signal = align_zones_stops.signal_graphique("GOLD", 1100, chemin=chemin)
            self.assertIsNone(align_zones_stops.signal_graphique("GOLD", 1000 + 400, chemin=chemin))
        texte = align_zones_stops.texte_signal("GOLD", signal)
        self.assertIn("Entrée : 3578.33  |  TopStep 3594.23", texte)
        self.assertIn("Objectif 1 : 3568.61", texte)
        self.assertFalse(align_bot.est_entree(texte))
        self.assertIn("ESSAI SHORT", align_bot.titre_notification(texte) or "")

        envois = []
        r = {"m1": [{"t": 1090, "c": 3578.0}]}
        etat = {}
        with patch.object(align_zones_stops, "signal_graphique", return_value=signal), \
                patch.object(align_bot, "proprio", return_value={"1"}), \
                patch.object(align_bot, "_envoi_sur", side_effect=lambda cid, **k: envois.append(cid) or True):
            self.assertTrue(align_bot.prevenir_signal_zone(etat, "GOLD", r, 1100))
            self.assertFalse(align_bot.prevenir_signal_zone(etat, "GOLD", r, 1120))
            parti = align_bot.prevenir_signal_zone({}, "GOLD", {"m1": [{"t": 1090, "c": 3570.5}]}, 1100)
        self.assertFalse(parti)
        self.assertEqual(["1"], envois)
