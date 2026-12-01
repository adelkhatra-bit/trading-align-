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
        self.assertIn("const suiteAnglaise = anglais && maintenant - voixDerniereFR < 60000;", source)
        self.assertIn("// Les nouvelles narrations rejoignent la file Web Speech : aucune phrase en cours n'est coupée.", source)
        start = source.index("function parlerLive(item, forcer = false, apresLecture = null) {")
        end = source.index("// Polling du relais Cloudflare", start)
        self.assertNotIn("window.speechSynthesis.cancel()", source[start:end])
        self.assertIn("window.speechSynthesis.cancel();", source)
        self.assertIn("window.speechSynthesis.cancel();", source)
        self.assertIn("utterance.lang = anglais ? 'en-US' : 'fr-FR';", source)
        self.assertIn("🇫🇷 → 🇬🇧 Voix", source)

    def test_voice_never_says_risk_and_prefers_natural_voice(self):
        source = LIVE_JS.read_text(encoding="utf-8")
        self.assertIn("\\brisques?\\b|\\brisks?\\b", source)
        self.assertIn("function choisirVoix(lang, speaker = 't')", source)
        self.assertIn("if (!v) {", source)
        self.assertIn("if (voixActive) {\n          voixEnAttente = { item, apresLecture };", source)
        self.assertIn("return 0;   // reprise à voiceschanged ou après les tentatives temporisées", source)   # v12.2.8 : sans voix naturelle, silence (plus de voix robot)
        self.assertIn("VOIX_PAR_ROLE", source)
        self.assertIn("utterance.voice = v;", source)

    def test_animation_toggle_remains_independent_and_persisted(self):
        source = LIVE_JS.read_text(encoding="utf-8")
        self.assertIn("align-live-animations", source)
        self.assertIn("localStorage.getItem('alignAnimationsEnabled')", source)
        self.assertIn("localStorage.setItem('alignAnimationsEnabled'", source)
        self.assertIn("document.documentElement.classList.toggle('align-animations-off', !animationsActives)", source)


if __name__ == "__main__":
    unittest.main()
