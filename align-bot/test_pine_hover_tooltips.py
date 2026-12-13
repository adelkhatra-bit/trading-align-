"""Hover-help contract for the TradingView Pine dashboards and plotted levels."""
from pathlib import Path
import unittest

PINE = Path(__file__).resolve().parent / "pine"


class TradingViewHoverTooltipContract(unittest.TestCase):
    def read(self, name):
        return (PINE / name).read_text(encoding="utf-8")

    def test_both_dashboards_expose_tooltips_on_every_table_cell(self):
        for name in ("ALIGN_MTF_PRO_v24.pine", "ALIGN_MTF_PRO_v25.pine"):
            source = self.read(name)
            cells = [line for line in source.splitlines() if "table.cell(" in line]
            self.assertTrue(cells, name)
            for line in cells:
                self.assertIn("tooltip=", line, f"{name}: {line.strip()}")

    def test_v25_execution_lines_have_hover_labels_with_explanations(self):
        source = self.read("ALIGN_MTF_PRO_v25.pine")
        for marker in (
            'eTP1 := label.new',
            'eTP2 := label.new',
            'eSL  := label.new',
            'eZone := label.new',
            'eZH := label.new',
            'eConf := label.new',
            'eRet := label.new',
            'eM1 := label.new',
            'eM4 := label.new',
            'eMD := label.new',
        ):
            line = next(line for line in source.splitlines() if marker in line)
            self.assertIn("tooltip=", line, marker)

    def test_v24_remains_context_only_and_v25_separates_preview_from_confirmation(self):
        v24 = self.read("ALIGN_MTF_PRO_v24.pine")
        v25 = self.read("ALIGN_MTF_PRO_v25.pine")
        self.assertIn("voirPlan = false", v24)
        self.assertIn("voirFibo = false", v24)
        self.assertIn("planPreviewUi", v25)
        self.assertIn("planConfirmedUi", v25)
        self.assertIn("bridgeConfirmed = bridgePlanValid", v25)
        self.assertIn("scoreV >= scoreMin", v25)


if __name__ == "__main__":
    unittest.main()
