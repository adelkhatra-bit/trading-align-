"""Régression : le scanner M1/M3/M5 ne publie plus côté public par défaut (pas de plan Pine v25)."""
import importlib
import os
import sys
import unittest
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))


class ScalpAutoPublicGateTests(unittest.TestCase):
    def test_default_is_disabled(self):
        with mock.patch.dict(os.environ, {}, clear=False):
            os.environ.pop("ALIGN_SCALP_AUTO_PUBLIC", None)
            import align_bot as ab
            ab = importlib.reload(ab)
            self.assertFalse(ab.SCALP_AUTO_PUBLIC_ENABLED)

    def test_explicit_opt_in_enables(self):
        with mock.patch.dict(os.environ, {"ALIGN_SCALP_AUTO_PUBLIC": "1"}):
            import align_bot as ab
            ab = importlib.reload(ab)
            self.assertTrue(ab.SCALP_AUTO_PUBLIC_ENABLED)


if __name__ == "__main__":
    unittest.main()
