import sys
import types
import os
import tempfile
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



import align_zones_stops


class MessageZoneTest(unittest.TestCase):
    ZONE = {"bas": 3585.8, "haut": 3590.2, "role": "support", "touches": 5}

    def test_une_seule_fois_tant_que_la_zone_est_recente(self):
        h = {"touchee": [self.ZONE]}
        z, memo = align_zones_stops.zone_a_signaler(h, 3588.0, None, 1000.0)
        self.assertEqual(z, self.ZONE)
        self.assertIsNone(align_zones_stops.zone_a_signaler(h, 3588.0, memo, 1600.0)[0])
        self.assertIsNotNone(align_zones_stops.zone_a_signaler(h, 3588.0, memo, 1000.0 + 5 * 3600)[0])

    def test_texte_information_sans_ordre(self):
        texte = align_zones_stops.texte_zone("GOLD", self.ZONE, 3588.0, 3.0)
        self.assertIn("SUPPORT", texte)
        self.assertIn("3580.80", texte)
        self.assertIn("rebonds (jours différents)", texte)
        self.assertRegex(texte, "sous le prix|au-dessus du prix|dans la zone")
        import align_bot
        self.assertIn("pas un ordre", align_bot.titre_notification(texte))
        self.assertIn("SUPPORT ATTEINT", align_bot.titre_notification(texte))
        self.assertLessEqual(len(texte.split("\n")), 7)

    def test_envoi_proprietaire_seul_et_silence_si_prix_fige(self):
        import align_bot
        from unittest import mock
        envoyes = []
        r = {"m1": [{"t": 10000, "c": 3588.0}], "atr": 3.0, "historique": {}}
        etat = {"proprio": ["1"], "chats": ["2"]}
        with mock.patch.object(align_zones_stops, "historique_graphique", return_value={"touchee": [self.ZONE]}), \
                mock.patch.object(align_bot, "_envoi_sur", side_effect=lambda cid, **k: envoyes.append(cid) or {"ok": True}):
            self.assertFalse(align_bot.prevenir_zone(etat, "GOLD", r, maintenant=20000))
            self.assertTrue(align_bot.prevenir_zone(etat, "GOLD", r, maintenant=10060))
            self.assertFalse(align_bot.prevenir_zone(etat, "GOLD", r, maintenant=10120))
        self.assertEqual(envoyes, ["1"])

    def test_zone_calculee_par_le_robot_jamais_annoncee(self):
        import align_bot
        from unittest import mock
        r = {"m1": [{"t": 10000, "c": 3588.0}], "atr": 3.0, "historique": {}}
        with mock.patch.object(align_zones_stops, "historique_graphique", return_value=None), \
                mock.patch.object(align_zones_stops, "zones_historiques", return_value={"touchee": [self.ZONE]}), \
                mock.patch.object(align_bot, "_envoi_sur") as envoi:
            self.assertFalse(align_bot.prevenir_zone({"proprio": ["1"]}, "GOLD", r, maintenant=10060))
        envoi.assert_not_called()


class ZonesDuGraphiqueTest(unittest.TestCase):
    PAQUET = {"symbol": "XAUUSD", "timeframe": "ZONES", "ecart_topstep": 15.9,
              "zones": [[3585.79, 3590.18, 5, 1], [3595.24, 3600.58, 3, -1], ["x", 1, 2, 3]]}

    def test_rangement_lecture_message_et_peremption(self):
        with tempfile.TemporaryDirectory() as d:
            chemin = os.path.join(d, "z_{}.json")
            self.assertTrue(align_zones_stops.enregistrer_graphique(self.PAQUET, 1000.0, chemin))
            h = align_zones_stops.historique_graphique("GOLD", 3588.0, 1100.0, chemin)
            self.assertEqual(1, len(h["touchee"]))
            texte = align_zones_stops.texte_zone("GOLD", h["touchee"][0], 3588.0, 3.0)
            self.assertIn("TopStep ≈ 3601.69 – 3606.08", texte)
            self.assertLessEqual(len(texte.split("\n")), 8)
            self.assertIsNone(align_zones_stops.historique_graphique("GOLD", 3588.0, 1000.0 + 3600, chemin))
            self.assertIsNone(align_zones_stops.historique_graphique("BTC", 3588.0, 1100.0, chemin))

    def test_le_bridge_ne_recoit_jamais_les_zones(self):
        import align_tv_mailbox_feeder as feeder
        recu = []
        with mock.patch.object(align_zones_stops, "enregistrer_graphique") as ranger:
            res = feeder.relay_once(lambda s: {"ok": True, "payloads": [self.PAQUET]} if s == "XAUUSD" else {"ok": False},
                                    lambda p: (recu.append(p), (200, {}))[1])
        self.assertEqual([], recu)
        ranger.assert_called_once()
        self.assertEqual("empty", res["XAUUSD"])

if __name__ == "__main__":
    unittest.main()


class TestZoneDitSaSource(unittest.TestCase):
    """Le message doit dire d'ou viennent ses bornes.

    Le 22 decembre, le message BTC annoncait 48674 - 49074 pendant que le graphique
    affichait 48689 - 48965. Les deux etaient justes : le graphique n'avait rien envoye,
    le bot avait calcule ses zones sur les bougies Bybit. Rien ne le disait, et les deux
    chiffres semblaient se contredire.
    """

    zone = {"role": "resistance", "bas": 48674.20, "haut": 49074.20, "touches": 4}

    def test_zones_du_graphique_nommees(self):
        texte = align_zones_stops.texte_zone("BTC", self.zone, 48680.80, 300.0,
                                             du_graphique=True)
        self.assertIn("Source : zones de ton graphique", texte)
        self.assertNotIn("le graphique n'a rien envoyé", texte)

    def test_calcul_du_bot_annonce_et_explique(self):
        texte = align_zones_stops.texte_zone("BTC", self.zone, 48680.80, 300.0,
                                             du_graphique=False)
        self.assertIn("Source : calcul du bot", texte)
        self.assertIn("le graphique n'a rien envoyé", texte)
        self.assertIn("peuvent différer", texte)

    def test_sans_information_aucune_ligne_de_source(self):
        texte = align_zones_stops.texte_zone("BTC", self.zone, 48680.80, 300.0)
        self.assertNotIn("Source :", texte)

    def test_la_zone_elle_meme_est_inchangee(self):
        for valeur in (None, True, False):
            texte = align_zones_stops.texte_zone("BTC", self.zone, 48680.80, 300.0,
                                                 du_graphique=valeur)
            self.assertIn("48674.20 – 49074.20", texte)
            self.assertIn("4 rebonds", texte)
