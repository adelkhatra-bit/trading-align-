"""Bibliotheque privee v2 (2 janvier 2027, accord d'Adel a 13 h 22) : deplacer n'est pas modifier."""
import hashlib
import re
import unittest

import pine_bibliotheque as b
import pine_construire as c
import pine_trois as p


class BibliothequeV2(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.texte = b.PUBLIEE.read_text(encoding="utf-8")
        cls.avant = {m: b.sans_o5(p.final(m)) for m in p.MARCHES}
        cls.fait = {m: b.servies(s) for m, s in cls.avant.items()}
        cls.apres = {m: b.avec_biblio(s, cls.fait[m]) for m, s in cls.avant.items()}

    def test_les_versions_publiees_ne_changent_plus_et_la_suivante_ne_fait_qu_ajouter(self):
        v2 = b.V2.read_text(encoding="utf-8")
        self.assertEqual(hashlib.sha256(v2.encode()).hexdigest()[:16], "8fc6354006cac16b")
        v3 = b.V3.read_text(encoding="utf-8")
        self.assertEqual(hashlib.sha256(v3.encode()).hexdigest()[:16], "ef110241948e5bc6")
        self.assertTrue(v3.startswith(v2.rstrip("\n")))
        v4 = b.V4.read_text(encoding="utf-8")
        self.assertEqual(hashlib.sha256(v4.encode()).hexdigest()[:16], "ce1f8d059439aa02")
        self.assertTrue(v4.startswith(v3.rstrip("\n")))
        v5 = b.V5.read_text(encoding="utf-8")
        self.assertEqual(hashlib.sha256(v5.encode()).hexdigest()[:16], "c009f7cf9829fa7a")
        self.assertTrue(v5.startswith(v4.rstrip("\n")))
        v6 = b.V6.read_text(encoding="utf-8")
        self.assertEqual(hashlib.sha256(v6.encode()).hexdigest()[:16], "bcc187c051f0ec97")
        nu = lambda x: {f: b._nu(b._code(x.replace("export f_", "f_"), f)) for f in c.fonctions(x.replace("export f_", "f_"))}
        avant, apres = nu(v5), nu(v6)
        self.assertEqual({f for f in apres if avant.get(f) != apres[f]}, {"f_eti"})      # placement au plus pres
        self.assertEqual(set(avant), set(apres))
        v7 = b.V7.read_text(encoding="utf-8")
        self.assertEqual(hashlib.sha256(v7.encode()).hexdigest()[:16], "0cdb7c803ac26b71")
        self.assertTrue(v7.startswith(v6.rstrip("\n")))
        v8 = b.V8.read_text(encoding="utf-8")
        self.assertEqual(hashlib.sha256(v8.encode()).hexdigest()[:16], "be1460bf3ede567d")
        avant, apres = nu(v7), nu(v8)
        self.assertEqual({f for f in apres if avant.get(f) != apres[f]}, {"f_jambe", "f_fib", "f_fibT", "f_pret"})      # dernier grand sommet ou creux
        self.assertEqual(set(avant) | {"f_jambe"}, set(apres))
        v9 = b.V9.read_text(encoding="utf-8")
        self.assertEqual(hashlib.sha256(v9.encode()).hexdigest()[:16], "789f00e14e019e9b")
        avant, apres = nu(v8), nu(v9)
        self.assertEqual({f for f in apres if avant.get(f) != apres[f]}, {"f_jambe"})      # la meche d'avant le sommet n'est pas un repli
        self.assertEqual(set(avant), set(apres))
        v10 = b.V10.read_text(encoding="utf-8")
        self.assertEqual(hashlib.sha256(v10.encode()).hexdigest()[:16], "a11a2b0dd94f490c")
        avant, apres = nu(v9), nu(v10)
        self.assertEqual({f for f in apres if avant.get(f) != apres[f]}, {"f_fib", "f_fibT", "f_fibL", "f_pret"})      # memoire de 5 bougies
        self.assertEqual(set(avant), set(apres))
        v11 = b.V11.read_text(encoding="utf-8")
        self.assertEqual(hashlib.sha256(v11.encode()).hexdigest()[:16], "c9b167515bf4ea44")
        avant, apres = nu(v10), nu(v11)
        self.assertEqual({f for f in apres if avant.get(f) != apres[f]}, {"f_pret", "f_dirF", "f_plan"})      # cloture validee, etiquettes du plan
        self.assertEqual(set(avant) | {"f_plan"}, set(apres))
        v12 = b.V12.read_text(encoding="utf-8")
        self.assertEqual(hashlib.sha256(v12.encode()).hexdigest()[:16], "9ebf44e8c85dc431")
        avant, apres = nu(v11), nu(v12)
        self.assertEqual({f for f in apres if avant.get(f) != apres[f]}, {"f_voyant", "f_cloture", "f_duree", "f_titre", "f_devant"})      # les lignes du tableau, deplacees
        avant, apres = nu(v12), nu(self.texte)
        self.assertEqual({f for f in apres if avant.get(f) != apres[f]}, {"f_plan"})
        self.assertEqual(set(avant), set(apres))
        self.assertEqual(self.texte, b.construire())

    def test_chaque_fonction_deplacee_a_le_code_exact_du_tableau(self):
        for m in p.MARCHES:
            lue = b.relire(self.apres[m], self.texte)
            for f in self.fait[m]:
                self.assertEqual(lue.get(f, b._nu(b._code(self.texte.replace("export f_", "f_"), f))), b._nu(b._code(self.avant[m], f)), (m, f))
            self.assertNotIn("f_couleur", self.fait[m])      # elle lit seuilOr sur l'or et l'ATR sur le BTC

    def test_rien_d_autre_ne_change(self):
        for m in p.MARCHES:
            fn, l = c.fonctions(self.avant[m]), self.avant[m].split("\n")
            sans = {i for f in self.fait[m] for i in range(fn[f][1], fn[f][2])}
            nu = lambda t: re.sub(r"CALCULS/\d+", "CALCULS/", t.replace("calc.", ""))
            self.assertEqual(nu("\n".join(x for i, x in enumerate(l) if i not in sans)), nu(self.apres[m]))

    def test_version_1_reste_telle_quelle(self):
        self.assertTrue(self.texte.startswith(c.construire(c.SOURCE.read_text(encoding="utf-8"))[1]))


if __name__ == "__main__":
    unittest.main()
