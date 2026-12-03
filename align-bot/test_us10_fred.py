"""Taux US 10 ans : la série FRED DGS10 remplace le CSV du Trésor, qui répond 404 depuis le changement de site."""
import unittest

import align_bot


class RendementsUs10FredTests(unittest.TestCase):
    def test_deux_dernieres_valeurs_publiees_en_ignorant_les_jours_sans_cotation(self):
        lignes = ["observation_date,DGS10", "2026-11-30,4.10", "2026-12-01,4.12", "2026-12-02,4.15", "2026-12-03,."]
        self.assertEqual(align_bot.rendements_us10_depuis_fred(lignes), (4.15, 4.12, "2026-12-02"))

    def test_refuse_une_serie_avec_moins_de_deux_valeurs_publiees(self):
        with self.assertRaises(ValueError):
            align_bot.rendements_us10_depuis_fred(["observation_date,DGS10", "2026-12-02,4.15", "2026-12-03,."])

    def test_la_date_iso_de_fred_est_acceptee_par_le_controle_de_fraicheur(self):
        recent = (align_bot.datetime.datetime.now(align_bot.PARIS).date()
                  - align_bot.datetime.timedelta(days=1)).isoformat()
        info = align_bot.us10_info({"macro": {"us10": (4.25, 4.20, recent)}})
        self.assertTrue(info["disponible"])
        self.assertEqual(info["rendement_pct"], 4.25)


if __name__ == "__main__":
    unittest.main()
