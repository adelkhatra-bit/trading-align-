"""Contrat : vrai OB au milieu exact ; zone structurelle au bord favorable ; stop sur le bord invalide."""
import pathlib
import unittest

PINE = (pathlib.Path(__file__).resolve().parent / "pine" / "ALIGN_TABLEAU.pine").read_text(encoding="utf-8")


class M1MidpointRetestTests(unittest.TestCase):
    def test_true_ob_keeps_midpoint_and_structure_zone_uses_favorable_edge(self):
        block = PINE.split("// Un vrai OB M1 conserve son entree au milieu exact", 1)[1].split("// Tout doit confirmer", 1)[0]
        self.assertIn("float prixZone = regEntree == 3 and not (cBloc or m1OBPlan) ? close : f_entreeZone(orB, orH, m1Sens, cBloc or m1OBPlan)", block)
        self.assertIn("pEnt := prixZone", block)
        self.assertNotIn("m1Sens == 1 ? orH : orB", block)

    def test_stop_comes_from_the_same_zone_as_the_entry(self):
        block = PINE.split("// Un vrai OB M1 conserve son entree au milieu exact", 1)[1].split("// Tout doit confirmer", 1)[0]
        self.assertIn("float stopPlan = f_stopZone(orB, orH, m1Sens, atr15, cBloc or m1OBPlan)", block)
        self.assertIn("pStop := stopPlan", block)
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
        self.assertIn("parM1 and (cBloc or m1OBPlan) and not f_stopOBValide(pEnt, pStop, atr15)", PINE)

    def test_legacy_zone_retest_uses_favorable_edge_and_matching_stop(self):
        block = PINE.split("f_conf(float bas", 1)[1].split("f_objectifs(", 1)[0]
        self.assertIn("role == 1 ? bl <= bas and av > bas : bh >= haut and av < haut", block)
        self.assertIn("e := f_entreeZone(bas, haut, role, false)", block)
        self.assertIn("s := role == 1 ? bas - margeStop : haut + margeStop", block)

        def touched(side, previous_close, low, high, zone_low, zone_high):
            return low <= zone_low and previous_close > zone_low if side == 1 else high >= zone_high and previous_close < zone_high
        self.assertTrue(touched(1, 120, 99, 121, 100, 110))
        self.assertFalse(touched(1, 120, 105, 121, 100, 110))
        self.assertTrue(touched(-1, 90, 89, 111, 100, 110))
        self.assertFalse(touched(-1, 90, 89, 105, 100, 110))

    def test_new_m1_mode_does_not_bypass_m1_m3_m5_authorization(self):
        self.assertIn("if not nouveau and sensFiltre != 0 and role == sensFiltre", PINE)
        self.assertIn("bool petitesAlignees = s1m != 0 and (regPetites < 2 or s1m == s3m) and (regPetites < 3 or s3m == s5m)", PINE)
        self.assertIn("nouveau and barstate.isconfirmed and finDecl", PINE)
        self.assertIn("petitesAlignees and s1m == m1Sens", PINE)

    def test_pending_plan_is_cancelled_when_stop_is_touched_before_entry(self):
        self.assertIn("f_stopTouche(int sens, float stop, float bas, float haut) =>", PINE)
        self.assertIn("bool stopToucheBarre = f_stopTouche(int(pSens), pStop, low, high)", PINE)
        self.assertIn("if stopToucheBarre or", PINE)
        self.assertIn("bool stopTouchePending = f_stopTouche(gSens, gStop, low, high)", PINE)
        self.assertIn("if stopTouchePending or", PINE)
        self.assertIn('annule := stopTouchePending ? "SL atteint avant le retest"', PINE)
        self.assertIn("and not f_stopTouche(int(pSens), pStop, low, high)", PINE)

        def touched_stop(side, stop, low, high):
            return low <= stop if side == 1 else high >= stop
        self.assertTrue(touched_stop(-1, 111, 100, 111))
        self.assertFalse(touched_stop(-1, 111, 100, 110))
        self.assertTrue(touched_stop(1, 99, 99, 110))
        self.assertFalse(touched_stop(1, 99, 100, 110))

    def test_no_extra_indicator_or_security_call(self):
        self.assertEqual(PINE.count("request.security("), 40)
        self.assertIn('indicator("ALIGN', PINE)
        self.assertIn('options=["Nouveau (M1)", "Ancien"]', PINE)


if __name__ == "__main__":
    unittest.main()
