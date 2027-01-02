"""Adel, 1er janvier 2027 : remplacer, dans le robot, le dollar calculé avec Swissquote par celui de TradingView.
TABLEAU GOLD lit TVC:DXY et l'écrit dans ses messages ; le robot ne lit que ce texte."""
import unittest
from unittest import mock

import align_bot as ab

T = 1_798_812_000


def evt(texte, marche="GOLD", t=T):
    return {"marche": marche, "texte": texte, "recu_ms": t * 1000}


class DollarGraphique(unittest.TestCase):
    def test_lit_le_prix_et_la_variation_du_graphique(self):
        for fleche, var, attendu in (("▲", "0.05", 0.05), ("▼", "-0.12", -0.12), ("—", "0", 0.0), ("—", ".01", 0.01)):
            etat = {}
            self.assertTrue(ab.noter_dollar_graphique(etat, evt(f"ENTRY READY · 💵 Dollar 107.445 {fleche} {var} % en 1 h · suite")))
            prix, variation, minutes = ab.dxy_info(etat, maintenant=T + 60)
            self.assertEqual((prix, minutes), (107.445, 60))
            self.assertAlmostEqual(variation, attendu, places=6)

    def test_avis_sur_l_or_consultatif(self):
        etat = {}
        ab.noter_dollar_graphique(etat, evt("💵 Dollar 107.445 ▲ 0.05 % en 1 h, confirme"))
        self.assertIsNone(ab.dollar_avis_or(etat, "GOLD", "SHORT", maintenant=T))
        self.assertEqual(ab.dollar_avis_or(etat, "GOLD", "LONG", maintenant=T), "dollar_non_confirme")
        self.assertIsNone(ab.dollar_avis_or(etat, "BTC", "LONG", maintenant=T))

    def test_rien_d_invente(self):
        etat = {}
        for e in (evt("sans dollar"), evt("💵 Dollar 107.445 ▲ 0.05 % en 1 h", marche="BTC"), evt("💵 Dollar NaN — NaN % en 1 h"), evt("💵 Dollar 107.445 ▲ 50 % en 1 h")):
            self.assertFalse(ab.noter_dollar_graphique(etat, e))
        self.assertIsNone(ab.dxy_info(etat, maintenant=T))
        ab.noter_dollar_graphique(etat, evt("💵 Dollar 107.445 ▲ 0.05 % en 1 h"))
        self.assertIsNone(ab.dxy_info(etat, maintenant=T + 16 * 60))      # plus de 15 minutes : indisponible

    def test_un_message_plus_ancien_ne_remplace_pas_le_dernier(self):
        etat = {}
        ab.noter_dollar_graphique(etat, evt("💵 Dollar 107.5 ▲ 0.05 % en 1 h"))
        self.assertFalse(ab.noter_dollar_graphique(etat, evt("💵 Dollar 106 ▼ -0.9 % en 1 h", t=T - 300)))
        self.assertEqual(ab.dxy_info(etat, maintenant=T)[0], 107.5)

    def test_plus_aucun_dollar_swissquote(self):
        appels = []

        def faux(url, **_):
            appels.append(url)
            return [{"spreadProfilePrices": [{"bid": 1.1, "ask": 1.1002}]}]
        etat = {"macro": {"dxy": [(T - 3600, 100.0), (T, 101.0)], "us10": None, "us10_t": T}}
        with mock.patch.object(ab, "http_json", side_effect=faux), mock.patch.object(ab, "lire_tableau", return_value=[]), mock.patch.object(ab.time, "time", return_value=T):
            ab.macro(etat)
        self.assertEqual([u.rsplit("/", 2)[-2:] for u in appels], [["EUR", "USD"]])      # contrôle EUR/USD conservé
        self.assertEqual(etat["macro"]["dxy"], [])
        self.assertAlmostEqual(etat["macro"]["eurusd"][-1][1], 1.1001)

    def test_macro_lit_les_messages_de_l_or_deja_recus(self):
        etat = {"macro": {"dxy": [], "us10": None, "us10_t": T, "eurusd": [(T, 1.1)]}}
        with mock.patch.object(ab, "lire_tableau", return_value=[evt("💵 Dollar 107.473 — -0.025 % en 1 h, neutre")]) as lire, mock.patch.object(ab.time, "time", return_value=T):
            ab.macro(etat)
            lire.assert_called_once_with("GOLD")
            self.assertEqual(ab.dxy_info(etat)[0], 107.473)


if __name__ == "__main__":
    unittest.main()
