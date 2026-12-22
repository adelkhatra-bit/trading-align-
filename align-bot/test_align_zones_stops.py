import sys
import types
import unittest
from unittest import mock

sys.modules.setdefault("websockets", types.SimpleNamespace(connect=None))

import align_zones_stops as z


def b(h, l):
    return {"h": h, "l": l}


class ZonesStopsTest(unittest.TestCase):
    def test_veille_sommets_et_chiffre_rond(self):
        serie = [b(100, 90), b(101, 91), b(102, 92), b(108, 85), b(102, 92), b(101, 91), b(100, 90)]
        r = {"atr": 4.0, "bd": [b(108.5, 84.5), b(101, 95)], "b15_long": serie}
        zones = z.zones_stops(r, "GOLD", 96.0)
        self.assertEqual([x["niveau"] for x in zones["au_dessus"]], [100.0, 108.0])
        self.assertEqual(zones["au_dessus"][1]["poids"], 2)
        self.assertEqual([x["niveau"] for x in zones["en_dessous"]], [90.0, 85.0])

    def test_sommet_deja_repris_ignore(self):
        serie = [b(100, 90)] * 3 + [b(108, 90)] + [b(100, 90)] * 3 + [b(120, 90)]
        self.assertEqual(z._pivots(serie, "h", 1), [])

    def test_donnees_absentes(self):
        self.assertEqual(z.zones_stops(None, "GOLD", 100), {"au_dessus": [], "en_dessous": []})

    def test_observation_ne_leve_jamais(self):
        import align_bot as ab
        with mock.patch.object(ab, "dxy_info", side_effect=RuntimeError("x")):
            ab.observer_alerte_fast({}, {"market": "GOLD", "price": 100.0})

    def test_observation_ecrite(self):
        import align_bot as ab
        import align_fast_detector as fd
        lignes = []
        with mock.patch.object(fd, "_journaliser_alerte", lignes.append):
            ab.observer_alerte_fast({}, {"market": "BTC", "price": 100.0, "state": "SETUP"})
        self.assertEqual(lignes[0]["type"], "observation")


if __name__ == "__main__":
    unittest.main()
