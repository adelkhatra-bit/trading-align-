"""ALIGN MARKET BREATH v1 : indicateur Pine v6 autonome, visuel uniquement.

Le module ne doit ni alimenter le bridge, ni créer d'alerte, ni dépendre de ALIGN_MTF_PRO_v25.
"""
from pathlib import Path
import unittest


PINE = Path(__file__).resolve().parent / "pine" / "ALIGN_MARKET_BREATH_v1.pine"


def code_only(source):
    """Texte Pine sans commentaires : tout ce qui suit // sur chaque ligne est ignoré."""
    return "\n".join(line.split("//", 1)[0] for line in source.splitlines())


class MarketBreathPineContract(unittest.TestCase):
    def setUp(self):
        self.source = PINE.read_text(encoding="utf-8")
        self.code = code_only(self.source)

    def test_pine_v6_indicator_only_never_strategy(self):
        self.assertTrue(self.source.startswith("//@version=6"))
        self.assertIn('indicator(title = "ALIGN MARKET BREATH v1"', self.code)
        self.assertNotIn("strategy(", self.code)
        self.assertNotIn("strategy.", self.code)

    def test_publishes_no_alert_webhook_or_bridge_payload(self):
        for forbidden in ("alert(", "alertcondition(", "webhook", "request.security(", "mailbox", "http"):
            self.assertNotIn(forbidden, self.code, forbidden)

    def test_true_range_average_and_compression_threshold_are_configurable(self):
        self.assertIn("trVal = ta.tr", self.code)
        self.assertIn("moyenne = ta.sma(trVal, longueurTR)", self.code)
        self.assertIn("coefCompression = input.float(0.7", self.code)
        self.assertIn("compression = pret and (trVal < coefCompression * moyenne)", self.code)

    def test_all_required_states_are_emitted(self):
        for etat in ("NORMAL", "COMPRESSION", "EXPANSION", "RELEASE", "POSSIBLE RETOUR"):
            self.assertIn(f'"{etat}"', self.code)

    def test_states_use_confirmed_candles_and_mark_candles_after_close(self):
        self.assertIn("barstate.isconfirmed", self.code)
        self.assertIn("barcolor(barstate.isconfirmed ? couleurMarquage : na", self.code)
        self.assertIn("plot.style_columns", self.code)

    def test_table_shows_timeframe_ratio_and_gauge(self):
        self.assertIn("timeframe.period", self.code)
        self.assertIn('str.tostring(ratio, "#.00")', self.code)
        self.assertIn("█", self.code)
        self.assertIn("(hors M1 / M3 / M5)", self.code)

    def test_no_secret_or_credential_in_source(self):
        lowered = self.source.lower()
        for word in ("token", "secret", "api_key", "apikey", "password"):
            self.assertNotIn(word, lowered)


if __name__ == "__main__":
    unittest.main()
