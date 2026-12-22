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

    @staticmethod
    def _serie(debut, sommet):
        h = [90, 91, 92, 93, 94, sommet, 94, 93, 92, 91, 90]
        return [{"h": v, "l": v - 30, "c": v - 2, "t": (debut + i) * 86400} for i, v in enumerate(h)]

    def _zones(self, prix, closes=()):
        h1 = [{"h": c, "l": c, "c": c, "t": i * 3600} for i, c in enumerate(closes)]
        return z.zones_historiques({"d1": self._serie(0, 100) + self._serie(20, 101), "h1": h1}, prix, 4.0, "GOLD")

    def test_resistance_touchee_deux_fois_stop_au_dessus(self):
        zone = self._zones(95.0)["au_dessus"][0]
        self.assertEqual((zone["bas"], zone["haut"], zone["touches"], zone["role"]), (100.0, 101.0, 2, "resistance"))
        self.assertEqual(zone["idee"], {"sens": "SHORT", "entree": 100.5, "stop": 102.0})

    def test_cassure_nette_change_le_role(self):
        zone = self._zones(100.5, closes=[106.5])["touchee"][0]
        self.assertEqual(zone["role"], "support")
        self.assertEqual(zone["idee"]["sens"], "LONG")

    def test_petite_cloture_au_dela_ne_casse_pas(self):
        self.assertEqual(self._zones(95.0, closes=[103.0])["au_dessus"][0]["role"], "resistance")

    def test_meche_au_dela_puis_retour_est_une_manipulation(self):
        h1 = [{"h": 104.0, "l": 98.0, "c": 99.0, "t": 0}]
        res = z.zones_historiques({"d1": self._serie(0, 100) + self._serie(20, 101), "h1": h1}, 99.0, 4.0, "GOLD")
        self.assertTrue(res["au_dessus"][0]["manipulation"])

    def test_une_seule_date_nest_pas_une_zone(self):
        res = z.zones_historiques({"1h": self._serie(0, 100), "4h": self._serie(0, 100)}, 95.0, 4.0, "GOLD")
        self.assertEqual(res["au_dessus"], [])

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
        self.assertIsNone(lignes[0]["dollar_historique"])

    def test_dollar_indisponible_ne_bloque_pas(self):
        import align_bot as ab
        ab._CACHE.pop(("dxy_hist", 60), None)
        ab._CACHE.pop(("dxy_hist", 1440), None)
        with mock.patch.object(ab, "http_json", side_effect=RuntimeError("x")):
            self.assertIsNone(ab.zones_dollar())


if __name__ == "__main__":
    unittest.main()
