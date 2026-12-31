"""Garde-fous anti-doublon pour la source de verite ALIGN TABLEAU."""
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parent
PINE = (ROOT / "pine" / "ALIGN_TABLEAU.pine").read_text(encoding="utf-8")


class AlignNoDuplicateSource(unittest.TestCase):
    def test_un_seul_indicateur_pine_dans_le_fichier_canonique(self):
        self.assertEqual(PINE.count("indicator("), 1)

    def test_un_seul_detecteur_order_block_m1(self):
        self.assertEqual(PINE.count("f_obM1() =>"), 1)
        self.assertEqual(PINE.count("[m1ObAB, m1ObAH, m1ObVB, m1ObVH] = f_obM1()"), 1)

    def test_affichage_entree_et_stop_reutilisent_les_niveaux_du_meme_detecteur(self):
        moteur = PINE.split("f_moteur() =>", 1)[1].split("Etat lu =", 1)[0]
        self.assertIn("f_stopOB(m1Sens == 1 ? m1ObAB : m1ObVB", moteur)
        self.assertIn("m1OBPlan ? f_entreeOB(m1Sens == 1 ? m1ObAB : m1ObVB", moteur)
        self.assertIn("float m1ObAB = etat.m1ObAB", PINE)
        self.assertIn("float m1ObVB = etat.m1ObVB", PINE)

    def test_source_canonique_et_non_deuxieme_moteur(self):
        self.assertIn('indicator("ALIGN TABLEAU"', PINE)
        self.assertNotIn('indicator("ALIGN TABLEAU 2"', PINE)
        self.assertNotIn("f_obM1Second", PINE)


if __name__ == "__main__":
    unittest.main()
