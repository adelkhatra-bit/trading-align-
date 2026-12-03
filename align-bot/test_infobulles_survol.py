"""Les infobulles TradingView (ENTRÉE, SL, TP, ZONE) doivent rester visibles au survol."""
from pathlib import Path
import unittest

LIVE_JS = Path(__file__).resolve().parent.parent / "docs" / "live" / "align-bande-live.user.js"


class InfobullesSurvol(unittest.TestCase):
    def test_prices_are_masked_in_tooltips_on_the_broadcast_overlay(self):
        source = LIVE_JS.read_text(encoding="utf-8")
        self.assertIn("function masquerNiveaux(t)", source)
        start = source.index("const obs = new MutationObserver(")
        observer = source[start:source.index("obs.observe(document.body", start)]
        self.assertIn("masquerNiveaux(t);", observer)

    def test_tooltips_are_not_hidden_by_the_live_band(self):
        source = LIVE_JS.read_text(encoding="utf-8")
        start = source.index("const obs = new MutationObserver(")
        end = source.index("obs.observe(document.body", start)
        observer = source[start:end]
        self.assertNotIn("style.visibility = 'hidden'", observer)
        self.assertIn("common-tooltip", observer)
        self.assertIn("teaserLigne(ligne)", observer)


if __name__ == "__main__":
    unittest.main()
