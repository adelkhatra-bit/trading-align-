"""The live banner and Telegram line events must use only Pine v25 execution levels."""
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1]


class LiveExecutionLinesSourceTests(unittest.TestCase):
    def test_execution_lines_are_read_only_from_canonical_v25_indicator(self):
        script = (ROOT / "docs" / "live" / "align-bande-live.user.js").read_text(encoding="utf-8")
        start = script.index("function lignesAlign()")
        end = script.index("// v7.5", start)
        reader = script[start:end]

        self.assertIn("ALIGN MTF PRO v25", reader)
        self.assertIn("if (!/ALIGN MTF PRO v25/i.test(titreSource)) continue;", reader)
        self.assertNotIn("if (!/ALIGN/.test(String(ds.title", reader)
        self.assertIn("const n = (o.t.match(/^\\s*(ENTRÉE|SL|TP1|TP2)\\b/) || [])[1];", reader)


if __name__ == "__main__":
    unittest.main()
