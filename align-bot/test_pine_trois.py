"""Adel, 1er janvier 2027 : trois indicateurs identiques (GOLD, BTC, DOLLAR), reglages separes, rien de perdu, moteur inchange."""
import unittest
from pathlib import Path

import pine_trois as p
from test_script_taille import mots

V64 = p.OFFICIEL.read_text(encoding="utf-8")


class TroisTableaux(unittest.TestCase):
    def test_sans_les_dessins_c_est_l_officielle_au_caractere_pres(self):
        for m in p.MARCHES:
            self.assertEqual(p.sans_ajouts(p.complet(m), m), V64)

    def test_les_trois_sont_identiques_sauf_nom_et_marche(self):
        def neutre(m):
            return p.complet(m).replace(f"TABLEAU {m}", "TABLEAU X").replace(f'"{p.MARCHES[m]}")\n    label.new', '"X")\n    label.new')
        self.assertEqual(neutre("GOLD"), neutre("BTC"))
        self.assertEqual(neutre("GOLD"), neutre("DOLLAR"))

    def test_le_robot_reconnait_la_version_installee(self):
        v = (Path(p.__file__).parent / "pine" / "VERSION_INSTALLEE").read_text().strip()
        for m in p.MARCHES:
            self.assertIn(f'VERSION_MOTEUR = "{v}"', p.complet(m))

    def test_les_dessins_n_envoient_aucune_alerte(self):
        for _, texte, _ in p.AJOUTS:
            self.assertNotIn("alert(", texte)
            self.assertNotIn("alertcondition", texte)

    def test_taille_et_fichiers_a_jour(self):
        for m in p.MARCHES:
            s = p.alleger(p.complet(m))
            self.assertLessEqual(mots(s), 29900)
            self.assertEqual((Path(p.__file__).parent / "pine" / "trois" / f"TABLEAU_{m}.pine").read_text(encoding="utf-8"), s)


if __name__ == "__main__":
    unittest.main()
