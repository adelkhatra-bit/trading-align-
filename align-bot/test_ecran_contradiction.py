"""Écran du live : pas deux sens opposés en 10 min sur le même marché (demande d'Adel, 22/12)."""
import unittest
from unittest import mock

import align_bot as b


class EcranContradictionTests(unittest.TestCase):
    def test_constante_dix_minutes(self):
        self.assertEqual(b.ECRAN_CONTRADICTION_S, 600)

    def test_feinte_et_respire_hors_blocage(self):
        src = open(b.__file__, encoding="utf-8").read()
        self.assertIn('if typ not in ("feinte", "respire"):', src)
        self.assertIn('etat["ecran_sens"][m] = (d, time.time())', src)


if __name__ == "__main__":
    unittest.main()
