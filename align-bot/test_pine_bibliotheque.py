"""Bibliotheque privee v2 (2 janvier 2027, accord d'Adel a 13 h 22) : deplacer n'est pas modifier."""
import re
import unittest

import pine_bibliotheque as b
import pine_construire as c
import pine_trois as p


class BibliothequeV2(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.texte, cls.fait = b.bibliotheque()
        cls.avant = b.sans_o5(p.final("GOLD"))
        cls.apres = b.avec_v2(cls.avant, cls.fait)

    def test_chaque_fonction_deplacee_a_le_code_exact_de_l_or(self):
        lue = b.relire(self.apres, self.texte)
        for f in self.fait:      # f_couleur lit seuilOr sur l'or et l'ATR sur le BTC : une premiere version l'aurait echangee
            self.assertEqual(lue.get(f, b._nu(b._code(self.texte.replace("export f_", "f_"), f))), b._nu(b._code(self.avant, f)), f)
        self.assertNotIn("f_couleur", self.fait)
        self.assertIn("f_couleur(int y", self.apres)

    def test_rien_d_autre_ne_change(self):
        fn, l = c.fonctions(self.avant), self.avant.split("\n")
        sans = {i for f in self.fait for i in range(fn[f][1], fn[f][2])}
        nu = lambda t: re.sub(r"CALCULS/\d", "CALCULS/", t.replace("calc.", ""))
        self.assertEqual(nu("\n".join(x for i, x in enumerate(l) if i not in sans)), nu(self.apres))

    def test_version_1_reste_telle_quelle_dans_la_version_2(self):
        v1 = c.construire(c.SOURCE.read_text(encoding="utf-8"))[1]
        self.assertTrue(self.texte.startswith(v1))

    def test_aucun_parametre_inutile(self):      # TradingView refuse la bibliotheque
        s = self.texte.replace("export f_", "f_")
        for f, (par, a, z) in c.fonctions(s).items():
            code = c.nu("\n".join(s.split("\n")[a:z])).split("=>", 1)[1]
            for x in par.split(","):
                if x.strip():
                    self.assertRegex(code, rf"\b{x.split()[-1]}\b", f)


if __name__ == "__main__":
    unittest.main()
