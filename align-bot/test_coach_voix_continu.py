"""Le coach vocal doit relire un commentaire IA toutes les 15 s, sans bulle ni changement visuel."""
import re
import unittest
from pathlib import Path

LIVE_JS = Path(__file__).resolve().parent.parent / "docs" / "live" / "align-bande-live.user.js"


class CoachVoixContinu(unittest.TestCase):
    def setUp(self):
        self.source = LIVE_JS.read_text(encoding="utf-8")

    def test_minuterie_15s_existe_et_parle_seulement(self):
        start = self.source.index("const voixContinuT = setInterval(")
        body = self.source[start:self.source.index("}, 15 * 1000);", start)]
        self.assertIn("parlerLive(fr, true)", body)
        self.assertNotIn("montrer(", body)
        self.assertNotIn("afficherIA(", body)

    def test_garde_fous_voix_active_et_confirmee(self):
        start = self.source.index("const voixContinuT = setInterval(")
        body = self.source[start:self.source.index("}, 15 * 1000);", start)]
        for garde in ("!voixActive", "!voixWorkerConfirmee", "!estProprietaireEcran()"):
            self.assertIn(garde, body)

    def test_version_12236(self):
        self.assertIn("@version      12.2.38", self.source)
        self.assertIn("const VERSION = '12.2.38'", self.source)


if __name__ == "__main__":
    unittest.main()


class TestChienDeGardeSynchronisation(unittest.TestCase):
    """v12.2.38 : le bouton coach ne doit jamais rester bloqué sur « SYNCHRONISATION »."""

    @classmethod
    def setUpClass(cls):
        cls.source = LIVE_JS.read_text(encoding="utf-8")

    def test_chien_de_garde_force_la_fin(self):
        self.assertIn("const chienDeGarde = setTimeout(() => terminer(false), 8000);", self.source)

    def test_fin_unique_et_annulation_du_chien(self):
        self.assertIn("if (termine) return;", self.source)
        self.assertIn("clearTimeout(chienDeGarde);", self.source)
