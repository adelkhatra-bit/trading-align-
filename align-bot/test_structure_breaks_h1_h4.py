"""Contrat BOS/CHoCH H1-H4 : cassure par clôture, propagée par ALIGN TABLEAU."""
import pathlib
import unittest

PINE = (pathlib.Path(__file__).resolve().parent / "pine" / "ALIGN_TABLEAU.pine").read_text(encoding="utf-8")


class StructureBreaksHigherTimeframes(unittest.TestCase):
    def test_bos_choch_uses_confirmed_swing_and_close_not_wick(self):
        fn = PINE.split("f_ob() =>", 1)[1].split("// Detection M1 dediee", 1)[0]
        self.assertIn("ta.pivothigh(high, 3, 3)", fn)
        self.assertIn("ta.pivotlow(low, 3, 3)", fn)
        self.assertIn("close > ph and structSens != 1", fn)
        self.assertIn("close < pl and structSens != -1", fn)
        self.assertNotIn("high > ph", fn)
        self.assertNotIn("low < pl", fn)

    def test_bos_and_choch_are_distinguished(self):
        fn = PINE.split("f_ob() =>", 1)[1].split("// Detection M1 dediee", 1)[0]
        self.assertIn("structType := structSens == -1 ? 3 : 1", fn)
        self.assertIn("structType := structSens == 1 ? 4 : 2", fn)

    def test_h1_h4_use_last_closed_bars_without_new_security_calls(self):
        self.assertIn('request.security(syminfo.tickerid, "60", f_ob(), lookahead=barmerge.lookahead_on)', PINE)
        self.assertIn('request.security(syminfo.tickerid, "240", f_ob(), lookahead=barmerge.lookahead_on)', PINE)
        self.assertIn("structSens[1], structType[1], structLevel[1], structTime[1]", PINE)
        self.assertEqual(PINE.count("request.security("), 39)

    def test_h1_h4_state_reaches_the_single_tableau_and_messages(self):
        for name in ("bosSensH1", "bosTypeH1", "bosLevelH1", "bosTimeH1",
                     "bosSensH4", "bosTypeH4", "bosLevelH4", "bosTimeH4"):
            self.assertIn(name, PINE)
        self.assertIn('"\\nStructure confirmee : H4 "', PINE)
        self.assertIn("f_structEvt(bosTypeH4, bosSensH4, bosLevelH4, bosTimeH4)", PINE)
        self.assertIn("f_structEvt(bosTypeH1, bosSensH1, bosLevelH1, bosTimeH1)", PINE)

    def test_structure_breaks_are_information_only_until_backtested(self):
        moteur = PINE.split("f_moteur() =>", 1)[1].split("\nEtat lu = ", 1)[0]
        self.assertNotIn("bosSensH1", moteur.split("bool m1Entre", 1)[1].split("float pSens", 1)[0])
        self.assertNotIn("bosSensH4", moteur.split("bool m1Entre", 1)[1].split("float pSens", 1)[0])


if __name__ == "__main__":
    unittest.main()
