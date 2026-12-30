"""Contrat de transport Telegram pour la préparation de retournement M1/M3."""

from pathlib import Path
import unittest


class PreparationTelegramPayload(unittest.TestCase):
    def setUp(self):
        self.source = Path(__file__).with_name("pine").joinpath("ALIGN_TABLEAU.pine").read_text(encoding="utf-8")
        marker = "// 1 ter. la 1 min et la 3 min ont tourne dans un order block : le retournement se prepare"
        start = self.source.index(marker)
        end = self.source.index("// Pre-alerte :", start)
        self.block = self.source[start:end]

    def test_preparation_uses_canonical_json_payload(self):
        self.assertIn('alert(f_bip(tPreparation, f_jbase("PREPARATION")', self.block)
        self.assertIn("f_jscen(scenZone)", self.block)
        self.assertIn("f_jsens(prepare)", self.block)
        self.assertIn("f_jtexte(tPreparation)", self.block)

    def test_preparation_keeps_readable_text_and_no_entry_levels(self):
        self.assertIn("RETOURNEMENT HAUSSIER EN PREPARATION", self.block)
        self.assertIn("RETOURNEMENT BAISSIER EN PREPARATION", self.block)
        self.assertIn("N'entre pas encore", self.block)
        self.assertNotIn('f_jp("entry"', self.block)
        self.assertNotIn('f_jp("sl"', self.block)
        self.assertNotIn('f_jp("tp1"', self.block)


if __name__ == "__main__":
    unittest.main()
