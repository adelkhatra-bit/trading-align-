"""La v72 ne compilait pas sur TradingView : un guillemet manquait dans f_force, et aucun test ne le voyait."""
import pathlib
import unittest

PINE = pathlib.Path(__file__).resolve().parent / "pine" / "ALIGN_TABLEAU.pine"


def chaine_ouverte(ligne):
    q, i = None, 0
    while i < len(ligne):
        c = ligne[i]
        if q:
            if c == "\\":
                i += 1
            elif c == q:
                q = None
        elif c in "\"'":
            q = c
        elif ligne.startswith("//", i):
            break
        i += 1
    return q is not None


class Guillemets(unittest.TestCase):
    def test_detecteur(self):
        self.assertTrue(chaine_ouverte('x + " rebonds'))
        self.assertFalse(chaine_ouverte("x + \" l'or\" // aujourd'hui"))

    def test_aucune_chaine_ouverte(self):
        fautes = [n for n, l in enumerate(PINE.read_text(encoding="utf-8").split("\n"), 1) if chaine_ouverte(l)]
        self.assertEqual(fautes, [])


if __name__ == "__main__":
    unittest.main()
