"""La source Pine active unique d'ALIGN doit rester ALIGN TABLEAU."""

from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parent
PINE_DIR = ROOT / "pine"
ARCHITECTURE = ROOT.parent / "docs" / "ALIGN_ARCHITECTURE.md"


class SourcePineUnique(unittest.TestCase):
    def test_un_seul_script_pine_actif(self):
        actifs = sorted(p.name for p in PINE_DIR.glob("*.pine"))
        self.assertEqual(actifs, ["ALIGN_TABLEAU.pine"])

    def test_architecture_designe_le_meme_indicateur(self):
        texte = ARCHITECTURE.read_text(encoding="utf-8")
        self.assertIn("align-bot/pine/ALIGN_TABLEAU.pine", texte)
        self.assertIn("ALIGN TABLEAU", texte)

    def test_anciens_scripts_reste_archives_et_non_actifs(self):
        archive = ROOT / "archive" / "pine"
        attendus = {
            "ALIGN_MTF_PRO_v24.pine",
            "ALIGN_MTF_PRO_v25.pine",
            "ALIGN_BTC_MTF_PRO_v25.pine",
        }
        self.assertTrue(attendus.issubset({p.name for p in archive.glob("*.pine")}))


if __name__ == "__main__":
    unittest.main()
