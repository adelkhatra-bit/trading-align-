"""Filtre structurel 1 h / 4 h : pas de LONG sous une résistance proche, pas de SHORT sur un support proche."""
from __future__ import annotations

import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import align_scalp_test as st
from test_align_scalp_test import NOW, ScalpTestScannerTests


class ZonesFilterTests(unittest.TestCase):
    def setUp(self):
        fixture = ScalpTestScannerTests("test_long_setup_returns_test_levels_and_never_executable")
        fixture.setUp()
        self.m1, self.m3, self.m5, self.price = fixture.m1, fixture.m3, fixture.m5, fixture.price

    def scan(self, zones):
        return st.scan_scalping_setup("BTC", self.m1, self.m3, self.m5, self.price, now=NOW, zones=zones)

    def test_sans_zone_le_setup_reste_valide(self):
        self.assertTrue(self.scan(())["valid"])

    def test_resistance_juste_au_dessus_bloque_le_long(self):
        r = self.scan((("H1", "up", self.price + 0.01, self.price + 0.05, 3),))
        self.assertFalse(r["valid"])
        self.assertIn("Zone structurelle", r["reason"])

    def test_prix_dans_une_resistance_bloque_le_long(self):
        r = self.scan((("H4", "in", self.price - 0.02, self.price + 0.02, 3),))
        self.assertFalse(r["valid"])

    def test_resistance_loin_ne_bloque_pas(self):
        r = self.scan((("H4", "up", self.price + 500.0, self.price + 600.0, 3),))
        self.assertTrue(r["valid"], r)

    def test_support_ne_bloque_pas_un_long(self):
        r = self.scan((("H1", "dn", self.price - 0.05, self.price - 0.01, 4),))
        self.assertTrue(r["valid"], r)

    def test_zone_malformee_est_ignoree(self):
        r = self.scan((("H1", "up", "n/a", None, "x"),))
        self.assertTrue(r["valid"], r)

    def test_support_proche_bloque_le_short(self):
        self.assertTrue(st._zone_contraire_proche(-1, 100.0, (("H1", "dn", 99.9, 99.95, 4),), 0.5))
        self.assertFalse(st._zone_contraire_proche(-1, 100.0, (("H1", "up", 100.5, 101.0, 3),), 0.5))


if __name__ == "__main__":
    unittest.main()
