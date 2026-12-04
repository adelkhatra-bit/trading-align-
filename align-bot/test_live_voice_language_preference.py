"""Regression tests for persistent visual animation control and coach button."""
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parent
LIVE_JS = ROOT.parent / "docs" / "live" / "align-bande-live.user.js"


class LiveVoiceLanguagePreference(unittest.TestCase):
    def test_language_selector_remains_separate_and_coach_button_remains(self):
        source = LIVE_JS.read_text(encoding="utf-8")
        self.assertIn("align-live-voice", source)
        self.assertIn("voixLangueBtn", source)
        self.assertIn("localStorage.getItem('alignVoixLangue')", source)
        self.assertIn("localStorage.setItem('alignVoixLangue'", source)
        # v12.2.7 (règle d'Adel) : plus de choix de langue, la voix dit le français PUIS l'anglais.
        # v12.2.42 : l'anglais suit toujours son français dans la file (plus de fenêtre de 60 s : suiteAnglaise supprimée)
        self.assertNotIn("const suiteAnglaise", source)
        self.assertIn("function voixAvancer()", source)
        self.assertIn("VOIX_FILE.push({", source)
        start = source.index("function parlerLive(item, forcer = false, apresLecture = null) {")
        end = source.index("// Polling du relais Cloudflare", start)
        self.assertNotIn("window.speechSynthesis.cancel()", source[start:end])
        self.assertIn("window.speechSynthesis.cancel();", source)
        self.assertIn("window.speechSynthesis.cancel();", source)
        self.assertIn("u.lang = langue === 'en' ? 'en-US' : 'fr-FR';", source)   # v12.2.42 : voixLire
        self.assertIn("🇫🇷 → 🇬🇧 Voix", source)

    def test_voice_never_says_risk_and_prefers_natural_voice(self):
        source = LIVE_JS.read_text(encoding="utf-8")
        self.assertIn("\\brisques?\\b|\\brisks?\\b", source)
        self.assertIn("function choisirVoix(lang, speaker = 't')", source)
        # v12.2.42 : sans voix naturelle, le repli à 4 niveaux parle avec l'étiquette « voix de secours » (plus de silence)
        self.assertIn("const choix = voixPourLocuteur(langue, seg.speaker);", source)
        self.assertIn("return { voice: autreNaturelle, secours: true, niveau: 3 };", source)
        self.assertIn("'🔊 COACH VOCAL ON (voix de secours)'", source)
        self.assertNotIn("voixEnAttente", source)
        self.assertIn("VOIX_PAR_ROLE", source)
        self.assertIn("if (choix.voice) u.voice = choix.voice;", source)

    def test_animation_toggle_remains_independent_and_persisted(self):
        source = LIVE_JS.read_text(encoding="utf-8")
        self.assertIn("align-live-animations", source)
        self.assertIn("localStorage.getItem('alignAnimationsEnabled')", source)
        self.assertIn("localStorage.setItem('alignAnimationsEnabled'", source)
        self.assertIn("document.documentElement.classList.toggle('align-animations-off', !animationsActives)", source)


if __name__ == "__main__":
    unittest.main()
