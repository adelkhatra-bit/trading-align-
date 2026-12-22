import sys
import types
import unittest
from datetime import datetime, timezone

sys.modules.setdefault("websockets", types.SimpleNamespace(connect=None))

import align_fast_detector as afd  # noqa: E402


class HeureParisTest(unittest.TestCase):
    def test_heure_paris_en_hiver_est_utc_plus_1(self):
        ts = datetime(2026, 12, 22, 9, 1, 0, tzinfo=timezone.utc).timestamp()
        self.assertEqual(afd._heure_paris(ts), "10:01:00")

    def test_heure_paris_format_hh_mm_ss(self):
        ts = datetime(2026, 12, 22, 9, 5, 7, tzinfo=timezone.utc).timestamp()
        self.assertRegex(afd._heure_paris(ts), r"^\d{2}:\d{2}:\d{2}$")


if __name__ == "__main__":
    unittest.main()
