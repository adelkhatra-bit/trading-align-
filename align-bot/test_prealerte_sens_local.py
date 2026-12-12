"""Régression : la pré-alerte ne doit pas annoncer un SHORT/LONG qui ressemble à un signal Pine."""
import unittest
import inspect
import align_bot as ab


class PrealerteSensLocal(unittest.TestCase):
    def test_entete_prealerte_dit_tendance_locale(self):
        src = inspect.getsource(ab)
        self.assertIn("tendance locale {sens}", src)
        self.assertIn("— pas un signal Pine", src)
        self.assertNotIn("PRÉALERTE {('M1/M3/M5' if ev.get('align_scope') == 'MICRO' else 'MTF')} • {sens} (", src)


if __name__ == "__main__":
    unittest.main()
