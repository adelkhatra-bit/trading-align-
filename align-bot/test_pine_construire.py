"""Le decoupage script + bibliotheque ne doit rien perdre : memes fonctions, memes reglages, memes alertes, memes dessins."""
import re
import unittest

import pine_construire as pc
from test_script_taille import mots

SOURCE = pc.SOURCE.read_text(encoding="utf-8")
SCRIPT, BIBLIO, NOMS = pc.construire(SOURCE)


class Decoupage(unittest.TestCase):
    def test_les_deux_fichiers_tiennent_dans_la_limite(self):
        self.assertLessEqual(mots(SCRIPT), 29900)
        self.assertLessEqual(mots(BIBLIO), 29900)

    def test_recomposition_identique_a_la_source(self):
        """Remettre les fonctions a leur place redonne la source, au caractere pres."""
        lignes = SOURCE.split("\n")
        fn, ok = pc.autonomes(SOURCE)
        self.assertEqual(sorted(ok), sorted(NOMS))
        dans_biblio = pc.fonctions(BIBLIO.replace("export ", ""))
        lib = BIBLIO.replace("export ", "").split("\n")
        for f in NOMS:
            _, a, b = fn[f]
            _, x, y = dans_biblio[f]
            self.assertEqual(lib[x:y], lignes[a:b], f)
        retire = set()
        for f in NOMS:
            retire |= set(range(fn[f][1], fn[f][2]))
        garde = [l for i, l in enumerate(lignes) if i not in retire]
        nu = SCRIPT.replace(pc.ALIAS + ".f_", "f_").split("\n")
        nu = [l for l in nu if not l.startswith("import ")]
        self.assertEqual(nu, garde)

    def test_chaque_appel_deplace_passe_par_la_bibliotheque(self):
        masque = pc.nu(SCRIPT)
        for f in NOMS:
            self.assertNotRegex(masque, rf"(?<![\w.]){f}\(", f)

    def test_ancien_moteur_reglages_alertes_dessins_conserves(self):
        self.assertIn('options=["Nouveau (M1)", "Ancien"]', SCRIPT)
        self.assertIn("f_conf(", SCRIPT)
        for motif in (r"^\w+ *= input", r"alert\(", r"box\.new\(", r"label\.new\(", r"line\.new\(", r"table\.cell\(", r"request\.security\("):
            self.assertEqual(len(re.findall(motif, SCRIPT, re.M)) + len(re.findall(motif, BIBLIO, re.M)), len(re.findall(motif, SOURCE, re.M)), motif)

    def test_la_bibliotheque_ne_trace_et_n_alerte_rien(self):
        for interdit in ("input", "alert(", "request.", "box.new", "label.new", "line.new", "strategy."):
            self.assertNotIn(interdit, pc.nu(BIBLIO))


if __name__ == "__main__":
    unittest.main()
