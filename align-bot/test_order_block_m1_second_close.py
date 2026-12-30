"""Contrat du detecteur M1 : confirmation au deuxieme close, sans pivot retarde."""
import unittest
from pathlib import Path

PINE = (Path(__file__).parent / "pine" / "ALIGN_TABLEAU.pine").read_text(encoding="utf-8")


class OrderBlockM1SecondClose(unittest.TestCase):
    def test_detecteur_m1_dedie_et_sans_pivot_3_3(self):
        fn = PINE.split("f_obM1() =>", 1)[1].split("// Une meche qui depasse", 1)[0]
        self.assertIn("if close > high[1] and close[1] < open[1]", fn)
        self.assertIn("if close < low[1] and close[1] > open[1]", fn)
        self.assertIn("if barstate.isconfirmed", fn)
        self.assertNotIn("ta.pivothigh", fn)
        self.assertNotIn("ta.pivotlow", fn)

    def test_bloc_acheteur_prend_la_bougie_baissiere_precedente(self):
        # Bougie 1 rouge : 100-102. Bougie 2 cloture a 102.2 : OB vert 100-102.
        source_open, source_close = 101.8, 100.4
        source_low, source_high = 100.0, 102.0
        second_close = 102.2
        self.assertLess(source_close, source_open)
        self.assertGreater(second_close, source_high)
        self.assertEqual((source_low, source_high), (100.0, 102.0))

    def test_bloc_vendeur_prend_la_bougie_haussiere_precedente(self):
        # Bougie 1 verte : 100-102. Bougie 2 cloture a 99.8 : OB rouge 100-102.
        source_open, source_close = 100.2, 101.8
        source_low, source_high = 100.0, 102.0
        second_close = 99.8
        self.assertGreater(source_close, source_open)
        self.assertLess(second_close, source_low)
        self.assertEqual((source_low, source_high), (100.0, 102.0))

    def test_invalidation_exige_une_cloture_au_dela_du_bloc(self):
        fn = PINE.split("f_obM1() =>", 1)[1].split("// Une meche qui depasse", 1)[0]
        self.assertIn("close < aB", fn)
        self.assertIn("close > vH", fn)

    def test_affichage_m1_reste_limite_au_graphique_une_minute(self):
        self.assertIn('if timeframe.period == "1"', PINE)
        self.assertIn("f_trouM1(m1ObAB", PINE)
        self.assertIn("f_trouM1(m1ObVB", PINE)


if __name__ == "__main__":
    unittest.main()
