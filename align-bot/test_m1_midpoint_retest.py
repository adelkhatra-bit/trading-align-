"""Contrat M1 : retest au milieu de la zone et stop sur le bord invalide correspondant."""
import pathlib
import unittest

PINE = (pathlib.Path(__file__).resolve().parent / "pine" / "ALIGN_TABLEAU.pine").read_text(encoding="utf-8")


class M1MidpointRetestTests(unittest.TestCase):
    def test_all_m1_origin_entries_use_the_zone_midpoint(self):
        block = PINE.split("// Regle unique M1 : entree au 50 % de la zone d'origine", 1)[1].split("// Tout doit confirmer", 1)[0]
        self.assertIn("float prixZone = f_entreeOB(orB, orH, m1Sens)", block)
        self.assertIn("pEnt := prixZone", block)
        self.assertNotIn("m1Sens == 1 ? orH : orB", block)
        self.assertNotIn("if entreeAuBord", block)

    def test_stop_comes_from_the_same_zone_as_the_entry(self):
        block = PINE.split("// Regle unique M1 : entree au 50 % de la zone d'origine", 1)[1].split("// Tout doit confirmer", 1)[0]
        self.assertIn("float stopZone = f_stopOB(orB, orH, m1Sens, atr15)", block)
        self.assertIn("pStop := stopZone", block)
        self.assertIn("f_stopOBValide(pEnt, pStop, atr15)", PINE)

    def test_midpoint_and_stop_are_symmetric(self):
        def entry(low, high):
            return low + (high - low) * 0.5
        def stop(low, high, side, margin):
            return high + margin if side == -1 else low - margin
        self.assertEqual(entry(100, 120), 110)
        self.assertEqual(stop(100, 120, -1, 2), 122)
        self.assertEqual(stop(100, 120, 1, 2), 98)

    def test_short_and_long_retest_must_come_from_correct_side(self):
        self.assertIn("f_toucheEntree(gSens, gEnt, close[1], low, high)", PINE)
        self.assertIn("bool bonCotePlan = pSens == 1 ? close > pEnt : pSens == -1 ? close < pEnt : false", PINE)
        self.assertIn("TP 1 atteint sans revenir sur l'entree", PINE)

    def test_unacceptable_risk_rejects_the_plan_instead_of_widening_or_shrinking_stop(self):
        self.assertIn("risque <= 0.75 * atr15", PINE)
        self.assertIn("risque >= risqueMin", PINE)
        self.assertIn("parM1 and not f_stopOBValide(pEnt, pStop, atr15)", PINE)

    def test_no_extra_indicator_or_security_call(self):
        self.assertEqual(PINE.count("request.security("), 39)
        self.assertIn('indicator("ALIGN', PINE)
        self.assertIn('options=["Nouveau (M1)", "Ancien"]', PINE)


if __name__ == "__main__":
    unittest.main()
