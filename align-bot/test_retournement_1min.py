"""Retournement 1 min en construction : dessin d'information, jamais une entrée. Mesure TradingView du 7 au 31 décembre 2026 (or)."""
import pathlib
import re
import unittest

PINE = (pathlib.Path(__file__).parent / "pine" / "ALIGN_TABLEAU.pine").read_text(encoding="utf-8")
BLOC = PINE[PINE.index("// ═══ RETOURNEMENT 1 MIN EN CONSTRUCTION ═══"):PINE.index("var array<box> trous")]


class Retournement(unittest.TestCase):
    def test_surcharge_symetrique_sur_les_trois_unites(self):
        self.assertIn("math.min(ta.highest((50 - etat.rsi1) * s, 21), ta.highest((50 - rsi3) * s, 21) + 5, ta.highest((50 - rsi5) * s, 21) + 10) >= 17", BLOC)
        ecart = lambda s, r1, r3, r5: min((50 - r1) * s, (50 - r3) * s + 5, (50 - r5) * s + 10)
        self.assertGreaterEqual(ecart(1, 33, 38, 43), 17)
        self.assertGreaterEqual(ecart(-1, 67, 62, 57), 17)
        self.assertLess(ecart(1, 34, 30, 30), 17)
        self.assertLess(ecart(-1, 70, 61, 70), 17)

    def test_entree_a_50_pour_cent_et_stop_derriere_l_extreme(self):
        self.assertIn("virE  := (virX + close) / 2\n        virX  -= virS * 0.1 * atr15", BLOC)

    def test_calcul_a_la_cloture_seulement(self):
        self.assertIn("if barstate.isconfirmed\n    if virS != 0", BLOC)

    def test_le_moteur_et_les_alertes_ne_lisent_pas_ces_variables(self):
        hors = PINE.replace(BLOC, "")
        lignes = [l for l in hors.split("\n") if re.search(r"\bvir[A-Z]\w*", l) and not l.strip().startswith("//")]
        self.assertTrue(lignes)
        for l in lignes:
            self.assertRegex(l, r"nomR|casR|f_trou\(|if virS|else if virA")
        self.assertNotIn("alert(", BLOC)
        moteur = PINE[PINE.index("f_moteur() =>"):PINE.index("Etat lu = request.security")]
        self.assertNotIn("virS", moteur)

    def test_dessin_avec_sa_case_et_jamais_pendant_une_position(self):
        self.assertIn('voirTour   = input.bool(true, "Dessiner le retournement 1 min en construction (information)"', PINE)
        self.assertIn("if voirTour and bonneUT and solide and vSens == 0", PINE)


if __name__ == "__main__":
    unittest.main()
