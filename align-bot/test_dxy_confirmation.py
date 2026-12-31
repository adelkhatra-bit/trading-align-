"""DXY reste un filtre de confirmation doux pour BTC/GOLD, jamais un moteur autonome."""
import pathlib
import unittest

PINE = (pathlib.Path(__file__).resolve().parent / "pine" / "ALIGN_TABLEAU.pine").read_text(encoding="utf-8")


class DxyConfirmationTests(unittest.TestCase):
    def test_un_seul_appel_dxy_h4_dans_budget_pine(self):
        self.assertEqual(PINE.count('request.security("TVC:DXY", "240", f_dir()'), 1)
        self.assertEqual(PINE.count("request.security("), 40)

    def test_dxy_confirme_en_inverse_sans_veto_dur(self):
        moteur = PINE.split("f_moteur() =>", 1)[1].split("Etat lu =", 1)[0]
        self.assertIn("dxyH4 == -m1Sens ? 5 : dxyH4 == m1Sens ? -5 : 0", moteur)
        self.assertIn("m1Conf := math.max(0, math.min(100, m1Conf))", moteur)
        filtre = moteur.split("// Le filtre mesure :", 1)[1].split("// ───────────────────────────── zones", 1)[0]
        self.assertNotIn("dxyH4", filtre)
        self.assertNotIn("dxyH4", moteur.split("bool m1Veto =", 1)[1].split("float m1Stop", 1)[0])

    def test_dxy_est_visible_dans_les_confirmations_mais_pas_source_de_signal(self):
        self.assertIn('" · DXY 4h "', PINE)
        self.assertIn("int dxyH4 = etat.dxyH4", PINE)
        self.assertIn("m1ObAB, m1ObAH, m1ObVB, m1ObVH, int(dxyH4)) : na", PINE)
        self.assertIn('bool moteurActif = not estDollar', PINE)
        self.assertIn('verdict := "💵 DOLLAR : INFORMATION"', PINE)

    def test_les_alertes_restent_limitees_a_la_m1_et_aux_marches_tradables(self):
        self.assertIn('bool bonneUT = timeframe.period == "1"', PINE)
        self.assertIn("bool preAlerte = bonneUT and moteurActif", PINE)
        self.assertIn("if bonneUT and planAffiche and not bipPlan", PINE)


if __name__ == "__main__":
    unittest.main()
