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

    def test_version_12241(self):
        self.assertIn("@version      12.2.41", self.source)
        self.assertIn("const VERSION = '12.2.41'", self.source)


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


class TestVoixSansCoupure(unittest.TestCase):
    """v12.2.40 : la voix coach n'est plus coupée par le keep-alive ni recoupée par ses relectures."""

    @classmethod
    def setUpClass(cls):
        cls.source = LIVE_JS.read_text(encoding="utf-8")

    def _corps_relecture(self):
        start = self.source.index("const voixContinuT = setInterval(")
        return self.source[start:self.source.index("}, 15 * 1000);", start)]

    def test_keep_alive_ne_met_jamais_la_synthese_en_pause(self):
        start = self.source.index("function demarrerKeepAliveVoix()")
        body = self.source[start:self.source.index("}, 10000);", start)]
        self.assertNotIn(".pause()", body)
        self.assertIn("if (s.speaking && s.paused) { s.resume(); }", body)

    def test_relecture_continue_attend_la_fin_de_la_phrase(self):
        body = self._corps_relecture()
        self.assertIn("window.speechSynthesis.speaking || window.speechSynthesis.pending", body)
        self.assertLess(body.index("window.speechSynthesis.speaking"), body.index("parlerLive(fr, true)"))

    def test_relecture_continue_n_appelle_jamais_cancel(self):
        self.assertNotIn("cancel()", self._corps_relecture())

    def test_phrase_gold_fr_puis_en_exacte_et_gold_seulement(self):
        self.assertIn("'Les unités de temps confirment la hausse. Le contexte général reste baissier, mais les grosses unités de temps confirment la hausse.'", self.source)
        self.assertIn("'Time frames confirm the rise. The broader context remains bearish, but the higher time frames confirm the rise.'", self.source)
        body = self._corps_relecture()
        self.assertIn("m === 'GOLD' && voixContinuN % 4 === 3", body)
        self.assertLess(body.index("parlerLive(frGold, true)"), body.index("parlerLive(enGold, true)"))
        self.assertNotIn("montrer(", body)
        self.assertNotIn("afficherIA(", body)
