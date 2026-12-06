"""Le coach vocal doit relire un commentaire IA toutes les 15 s, sans bulle ni changement visuel."""
import re
import unittest
from pathlib import Path

LIVE_JS = Path(__file__).resolve().parent.parent / "docs" / "live" / "align-bande-live.user.js"


def corps_convtick(source):
    """v12.2.42 : la relecture est le moteur de dialogue (convTick), plus le setInterval 15 s."""
    start = source.index("function convTick()")
    return source[start:source.index("function demarrerDialogue()", start)]


class CoachVoixContinu(unittest.TestCase):
    def setUp(self):
        self.source = LIVE_JS.read_text(encoding="utf-8")

    def test_minuterie_15s_existe_et_parle_seulement(self):
        """v12.2.42 : la relecture 15 s est remplacée par le moteur de dialogue (convTick toutes les 1,5 s,
        file de voix). Garantie conservée : la relecture ne déclenche jamais d'affichage (montrer / afficherIA)."""
        body = corps_convtick(self.source)
        self.assertIn("VOIX_FILE.push(", body)
        self.assertIn("voixAvancer();", body)
        self.assertNotIn("montrer(", body)
        self.assertNotIn("afficherIA(", body)
        self.assertIn("setInterval(convTick, 1500)", self.source)

    def test_garde_fous_voix_active_et_confirmee(self):
        """v12.2.42 : la porte « Worker confirmé » a été retirée : c'était la cause du silence (la voix attendait
        une confirmation qui pouvait arriver en retard). Les gardes qui restent : voix active et propriétaire d'écran.
        Le test vérifie donc que la porte n'est plus là, au lieu de la réclamer."""
        body = corps_convtick(self.source)
        for garde in ("!voixActive", "!estProprietaireEcran()"):
            self.assertIn(garde, body)
        start = self.source.index("function parlerLive(")
        fin = self.source.index("\n  }", start)
        self.assertNotIn("!voixWorkerConfirmee", self.source[start:fin])

    def test_version_12241(self):
        """Version pin mise à jour en 12.2.45 (le test s'appelait _12241 ; le nom est gardé pour l'historique)."""
        self.assertIn("@version      12.2.45", self.source)
        self.assertIn("const VERSION = '12.2.45'", self.source)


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
        return corps_convtick(self.source)

    def test_keep_alive_ne_met_jamais_la_synthese_en_pause(self):
        start = self.source.index("function demarrerKeepAliveVoix()")
        body = self.source[start:self.source.index("}, 10000);", start)]
        self.assertNotIn(".pause()", body)
        self.assertIn("if (s.speaking && s.paused) { s.resume(); }", body)

    def test_relecture_continue_attend_la_fin_de_la_phrase(self):
        """v12.2.42 : on attend la fin réelle de la phrase en cours (file VOIX_FILE et voixEnCours), pas un délai estimé."""
        body = self._corps_relecture()
        self.assertIn("VOIX_FILE.length || voixEnCours", body)

    def test_relecture_continue_n_appelle_jamais_cancel(self):
        self.assertNotIn("cancel()", self._corps_relecture())

    def test_phrase_gold_fr_puis_en_exacte_et_gold_seulement(self):
        """v12.2.42 : la phrase GOLD figée (PHRASE_GOLD) est remplacée par un dialogue continu : le français d'abord,
        puis le même dialogue en anglais. v12.2.45 : ce dialogue est le débat Thomas / Leïla (dialogue.fr puis
        dialogue.en). Le marché affiché filtre la lecture."""
        self.assertNotIn("PHRASE_GOLD", self.source)
        body = self._corps_relecture()
        self.assertLess(body.index("dialogue.fr.map("), body.index("dialogue.en.map("))
        self.assertIn("en: true", body)
        self.assertIn("marche", body)
        self.assertNotIn("montrer(", body)
        self.assertNotIn("afficherIA(", body)
