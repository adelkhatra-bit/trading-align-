"""Préalerte « ça baisse » muette quand le prix rebondit ou touche un support (22 déc. 2026)."""
import unittest
from unittest import mock

import align_fast_detector as d

SUPPORT = {"au_dessus": [], "en_dessous": [], "touchee": [{"role": "support"}]}
VIDE = {"au_dessus": [], "en_dessous": [], "touchee": []}


class ContreLePrixTests(unittest.TestCase):
    def etat(self, prix):
        e = d.MarketState(symbol="XAUUSD", label="GOLD")
        e.watch_prices.extend((1000.0 + i, p) for i, p in enumerate(prix))
        return e

    def raison(self, etat, direction, prix, zones=VIDE):
        with mock.patch.object(d.align_zones_stops, "historique_graphique", return_value=zones):
            return d._contre_le_prix(etat, direction, prix, prix, now=1010.0)

    def test_rebond_contre_une_baisse(self):
        self.assertEqual(self.raison(self.etat([3580.0, 3568.0]), -1, 3576.0), "REBOND_EN_COURS")

    def test_repli_contre_une_hausse(self):
        self.assertEqual(self.raison(self.etat([3560.0, 3580.0]), 1, 3572.0), "REPLI_EN_COURS")

    def test_baisse_qui_continue(self):
        self.assertEqual(self.raison(self.etat([3580.0, 3570.0]), -1, 3570.0), "")

    def test_prix_sur_un_support(self):
        self.assertEqual(self.raison(self.etat([3574.0]), -1, 3574.0, SUPPORT), "ZONE_SUPPORT")
        self.assertEqual(self.raison(self.etat([3574.0]), 1, 3574.0, SUPPORT), "")


if __name__ == "__main__":
    unittest.main()
