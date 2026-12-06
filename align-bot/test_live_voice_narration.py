"""Regression : la narration de marché affichée sur la bande doit être lue à voix haute (v12.2.9)."""
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parent
LIVE_JS = ROOT.parent / "docs" / "live" / "align-bande-live.user.js"


class LiveVoiceNarration(unittest.TestCase):
    def setUp(self):
        self.source = LIVE_JS.read_text(encoding="utf-8")

    def test_voice_accepts_market_narration_source(self):
        self.assertIn("!['ia', 'marche', 'coach'].includes(item.source)", self.source)

    def test_bandeshow_forwards_source_to_montrer(self):
        self.assertIn("function bandeShow(txt, source)", self.source)
        self.assertIn("montrer(txt, false, 1, undefined, false, source)", self.source)

    def test_market_narration_is_shown_silently_while_the_debate_speaks(self):
        # v12.2.45 : la narration de marché reste affichée sur la bande sans être lue ; le débat Thomas / Leïla porte la voix.
        self.assertIn("bandeShow(L[Math.floor(tendN / 3) % L.length].replace('{m}', m), undefined)", self.source)
        self.assertNotIn("parleNarration", self.source)

    def test_enabling_voice_never_replays_cached_old_commentary(self):
        # v12.2.42 : le nettoyage du cache se fait dans le gestionnaire du clic d'activation
        start = self.source.index("voixBtn.addEventListener('click', () => {")
        end = self.source.index("\n    } else {", start)
        activation = self.source[start:end]
        self.assertIn("dernierDialogueCoach = null;", activation)
        self.assertIn("dernierDialogueCoachTs = Date.now();", activation)
        self.assertNotIn("jouerDialogueCoach(dialogue, true)", activation)
        self.assertNotIn("parlerLive(dernier.fr, true)", activation)

        storage = self.source.index("window.addEventListener('storage'")
        storage_end = self.source.index("\n    } else {", storage)
        synced_activation = self.source[storage:storage_end]
        self.assertIn("dernierDialogueCoachTs = Date.now();", synced_activation)
        # v12.2.42 : le cache « dernier commentaire IA » est écrit mais jamais relu pour parler : il ne peut pas rejouer une ancienne phrase.
        # Le garde-fou réel contre un dialogue ancien est l'horodatage (ts <= dernierDialogueCoachTs).
        self.assertNotIn("parlerLive(dernierCommentaireIA", self.source)
        self.assertNotIn("dernierCommentaireIA.", self.source)
        self.assertNotIn("parlerLive(dernierDialogueCoach", self.source)
        self.assertIn("ts <= dernierDialogueCoachTs", self.source)
        self.assertNotIn("parlerLive(dernier.fr, true)", synced_activation)

    def test_ai_comments_still_spoken(self):
        self.assertIn("coeurs(1, ['🧠', '📡'], undefined, phrase, anglais)", self.source)
        self.assertIn("const dureeFR = parlerLive(fr);", self.source)
        self.assertIn("if (dureeFR > 0 && en.anglaisTraduit) parlerLive(en);", self.source)


if __name__ == "__main__":
    unittest.main()
