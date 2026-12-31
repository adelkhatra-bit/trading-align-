"""Contrat M1 : OB confirme a la deuxieme cloture, et partage avec le plan."""
from pathlib import Path
import unittest

PINE = (Path(__file__).parent / "pine" / "ALIGN_TABLEAU.pine").read_text(encoding="utf-8")


class OrderBlockM1DeuxiemeCloture(unittest.TestCase):
    def test_confirmation_immediate_sur_la_bougie_suivante(self):
        fn = PINE.split("f_obM1() =>", 1)[1].split("// Une meche qui depasse", 1)[0]
        self.assertIn("if barstate.isconfirmed", fn)
        self.assertIn("if close > high[1] and close[1] < open[1]", fn)
        self.assertIn("if close < low[1] and close[1] > open[1]", fn)
        self.assertNotIn("sourceBear", fn)
        self.assertNotIn("sourceBull", fn)
        self.assertNotIn("ta.pivothigh", fn)
        self.assertNotIn("ta.pivotlow", fn)

    def test_un_seul_detecteur_est_utilise_par_le_moteur(self):
        self.assertEqual(PINE.count("f_obM1() =>"), 1)
        self.assertEqual(PINE.count("[m1ObAB, m1ObAH, m1ObVB, m1ObVH] = f_obM1()"), 1)

    def test_entree_et_stop_conservent_le_meme_ob(self):
        moteur = PINE.split("f_moteur() =>", 1)[1].split("Etat lu =", 1)[0]
        self.assertIn("bool m1OBPlan = not solide", moteur)
        self.assertIn("f_stopOB(m1Sens == 1 ? m1ObAB : m1ObVB", moteur)
        self.assertIn("m1OBPlan ? f_entreeOB(m1Sens == 1 ? m1ObAB : m1ObVB", moteur)
        self.assertIn("float prixZone = regEntree == 3 and not (cBloc or m1OBPlan) ? close : f_entreeZone(orB, orH, m1Sens, cBloc or m1OBPlan)", moteur)
        self.assertIn("float stopPlan = f_stopZone(orB, orH, m1Sens, atr15, cBloc or m1OBPlan)", moteur)


if __name__ == "__main__":
    unittest.main()
