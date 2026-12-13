"""Réglage « Score minimum d'entrée » : 75 par défaut (comportement d'origine), seul seuil utilisé partout."""
import os, re, unittest

PINE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "pine", "ALIGN_MTF_PRO_v25.pine")


class ScoreMinimum(unittest.TestCase):
    def setUp(self):
        self.src = open(PINE, encoding="utf-8").read()

    def test_reglage_par_defaut_75_et_bornes(self):
        m = re.search(r'scoreMin = input\.int\((\d+), "Score minimum d\'entrée \(sur 100\)", minval=(\d+), maxval=(\d+)', self.src)
        self.assertIsNotNone(m)
        self.assertEqual(m.groups(), ("75", "60", "95"))

    def test_plus_aucun_seuil_75_en_dur(self):
        self.assertNotIn("scoreV >= 75", self.src)
        self.assertEqual(self.src.count("scoreV >= scoreMin"), 3)   # tableau, décision affichée, envoi au bot

    def test_preview_reste_sous_le_seuil(self):
        self.assertIn("scoreV >= 60", self.src)                    # la préalerte reste à 60, le réglage ne descend pas plus bas


if __name__ == "__main__":
    unittest.main()
