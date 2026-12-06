"""ALIGN DYNAMIC TRAIL v1 : ligne de protection visuelle en Pine v6, sans ordre ni alerte.

Le niveau ne doit jamais reculer dans le sens défavorable, et le module ne doit ni
alimenter le bridge, ni créer d'alerte, ni dépendre de ALIGN_MTF_PRO_v25.
"""
from pathlib import Path
import unittest


PINE = Path(__file__).resolve().parent / "pine" / "ALIGN_DYNAMIC_TRAIL_v1.pine"


def code_only(source):
    """Texte Pine sans commentaires : tout ce qui suit // sur chaque ligne est ignoré."""
    return "\n".join(line.split("//", 1)[0] for line in source.splitlines())


class DynamicTrailPineContract(unittest.TestCase):
    def setUp(self):
        self.source = PINE.read_text(encoding="utf-8")
        self.code = code_only(self.source)

    def test_pine_v6_indicator_only_never_strategy(self):
        self.assertTrue(self.source.startswith("//@version=6"))
        self.assertIn('indicator(title = "ALIGN DYNAMIC TRAIL v1"', self.code)
        self.assertNotIn("strategy(", self.code)
        self.assertNotIn("strategy.", self.code)

    def test_visual_only_no_order_alert_webhook_or_bridge(self):
        for forbidden in ("alert(", "alertcondition(", "webhook", "request.security(", "mailbox", "http"):
            self.assertNotIn(forbidden, self.code, forbidden)
        self.assertIn("Aucun ordre, aucune alerte, pas un stop broker", self.code)

    def test_trail_is_drawn_with_line_new_and_updated_in_place(self):
        self.assertIn("line.new(bar_index, niveauTrail, bar_index, niveauTrail", self.code)
        self.assertIn("line.set_xy2(ligneTrail, bar_index, niveauTrail)", self.code)

    def test_trail_never_moves_against_the_position(self):
        # LONG : le niveau ne descend jamais ; SHORT : il ne monte jamais.
        self.assertIn("nouveauNiveau := estLong ? math.max(niveauTrail, niveauCandidat) : math.min(niveauTrail, niveauCandidat)", self.code)

    def test_candidate_below_recent_low_for_long_and_above_recent_high_for_short(self):
        self.assertIn(
            "niveauCandidat = estLong ? plusBasRecent - atrVal * multiplicateurATR : plusHautRecent + atrVal * multiplicateurATR",
            self.code,
        )

    def test_recalculation_requires_close_beyond_previous_extreme(self):
        self.assertIn("cassure = estLong ? close > plusHautPrec : close < plusBasPrec", self.code)
        self.assertIn("ta.highest(high[1], lookback)", self.code)
        self.assertIn("ta.lowest(low[1], lookback)", self.code)

    def test_updates_only_on_confirmed_bars(self):
        self.assertIn("if barstate.isconfirmed and activerTrailing and not na(niveauCandidat)", self.code)

    def test_user_parameters_are_exposed(self):
        self.assertIn('direction = input.string("LONG", "Direction", options = ["LONG", "SHORT"]', self.code)
        self.assertIn("activerTrailing = input.bool(true", self.code)
        self.assertIn("lookback = input.int(10", self.code)
        self.assertIn("longueurATR = input.int(14", self.code)
        self.assertIn("multiplicateurATR = input.float(2.0", self.code)
        self.assertIn("couleurLigne = input.color(", self.code)
        self.assertIn("epaisseurLigne = input.int(2", self.code)

    def test_no_secret_or_credential_in_source(self):
        lowered = self.source.lower()
        for word in ("token", "secret", "api_key", "apikey", "password"):
            self.assertNotIn(word, lowered)


if __name__ == "__main__":
    unittest.main()
