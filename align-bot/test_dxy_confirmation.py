"""DXY reste une confirmation douce, jamais un moteur de signal."""
import pathlib
import unittest

PINE = (pathlib.Path(__file__).resolve().parent / "pine" / "ALIGN_TABLEAU.pine").read_text(encoding="utf-8")

class DxyConfirmationTests(unittest.TestCase):
    def test_un_seul_appel_dxy_h4_dans_budget_pine(self):
        self.assertEqual(PINE.count('request.security("TVC:DXY", "240", f_dir()'), 1)
        self.assertEqual(PINE.count("request.security("), 40)

    def test_dxy_confirme_en_inverse_sans_veto_dur(self):
        moteur = PINE.split("f_moteur() =>", 1)[1].split("Etat lu =", 1)[0]
        self.assertIn("estOr and not na(dxyH4)", moteur)
        self.assertIn("dxyH4 == -m1Sens ? 5 : dxyH4 == m1Sens ? -5 : 0", moteur)
        bloc_note = moteur.split("int m1Conf =", 1)[1].split("bool m1Veto =", 1)[0]
        self.assertNotIn("(estOr or estBtc)", bloc_note)
        self.assertIn("m1Conf := math.max(0, math.min(100, m1Conf))", moteur)
        self.assertNotIn("dxyH4", moteur.split("bool m1Veto =", 1)[1].split("float m1Stop", 1)[0])

    def test_dxy_est_affiche_mais_ne_declenche_aucun_signal(self):
        self.assertIn('" · DXY 4h "', PINE)
        self.assertIn("int dxyH4 = etat.dxyH4", PINE)
        self.assertIn('bool bonneUT = timeframe.period == "1"', PINE)
        self.assertIn("bool moteurActif = not estDollar", PINE)

if __name__ == "__main__":
    unittest.main()
