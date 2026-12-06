"""Le survol ENTRÉE / SL / TP / zone doit expliquer la ligne, sans jamais afficher de prix."""
import re
import unittest
from pathlib import Path

LIVE_JS = Path(__file__).resolve().parent.parent / "docs" / "live" / "align-bande-live.user.js"


def _teaser_body(source):
    start = source.index("function teaserLigne(t)")
    return source[start:source.index("function couleurLigne", start)]


class SurvolExplications(unittest.TestCase):
    def test_chaque_ligne_a_une_explication_propre(self):
        body = _teaser_body(LIVE_JS.read_text(encoding="utf-8"))
        for marqueur in ("SL :", "TP :", "ENTRÉE :", "ZONE DE RETOURNEMENT", "Ligne du plan"):
            self.assertIn(marqueur, body)

    def test_aucun_prix_dans_les_explications(self):
        # Les unités de temps (1 min, 3 min) sont autorisées ; aucun prix ni décimal.
        body = _teaser_body(LIVE_JS.read_text(encoding="utf-8"))
        textes = re.findall(r"'([^']*)'", body)
        for texte in textes:
            self.assertIsNone(re.search(r"\d{3,}|\d[.,]\d", texte), texte)

    def test_version_bumpee(self):
        texte = LIVE_JS.read_text(encoding="utf-8")
        self.assertIn("@version      12.2.45", texte)
        self.assertIn("const VERSION = '12.2.45'", texte)


if __name__ == "__main__":
    unittest.main()
