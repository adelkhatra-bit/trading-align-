"""MICROPULSE_SIMPLE : source séparée d'ALIGN, de la boîte Cloudflare jusqu'à la chaîne Telegram du bon marché."""
import json
import re
import unittest
import urllib.parse
from unittest import mock

import align_bot as ab
import align_micropulse as mp
import align_tv_bridge as bridge
import align_tv_mailbox_feeder as feeder

INGEST = "i" * 40
READ = "r" * 40
T0 = 1_800_000_000_000


def alerte(**extra):
    base = {"source": "MICROPULSE_SIMPLE", "event": "ENTRY_LONG", "tickerid": "COINBASE:BTCUSD",
            "bar_time": "2026-12-13T18:00:00Z", "interval": "1", "close": 47900.0,
            "entry": 47903.03, "sl": 47885.25, "tp": 47940.96}
    base.update(extra)
    return base


def normalise(recu_ms=T0, **extra):
    evt, erreur = mp.normaliser(alerte(**extra), recu_ms)
    assert erreur is None, erreur
    return evt


class ValidationTests(unittest.TestCase):
    def test_entree_valide_et_marche_vient_du_graphique(self):
        evt = normalise()
        self.assertEqual((evt["marche"], evt["sens"], evt["type"]), ("BTC", "LONG", "ENTRY"))
        gold = normalise(tickerid="FOREXCOM:XAUUSD", event="ENTRY_SHORT", entry=2400, sl=2410, tp=2380, close=2400)
        self.assertEqual((gold["marche"], gold["sens"], gold["symbole"]), ("GOLD", "SHORT", "XAUUSD"))

    def test_un_symbole_libre_ne_change_pas_le_marche(self):
        self.assertEqual(normalise(symbol="XAUUSD")["marche"], "BTC")

    def test_refus_fail_closed(self):
        cas = {
            "nasdaq": dict(tickerid="FX:NAS100"),
            "ambigu": dict(tickerid="X:BTCXAU"),
            "evenement": dict(event="ENTRY_PEUT_ETRE"),
            "source": dict(source="ALIGN_MTF_PRO_V25"),
            "niveau absent": dict(sl=None),
            "NaN": dict(tp="NaN"),
            "negatif": dict(entry=-5),
            "booleen": dict(entry=True),
            "long avec SL au-dessus": dict(sl=47950.0),
            "long avec TP sous l'entree": dict(tp=47800.0),
            "short avec geometrie de long": dict(event="ENTRY_SHORT"),
            "entree loin du cours": dict(close=40000.0),
            "cours absent": dict(close=None),
            "unite M5": dict(interval="5"),
            "unite mensuelle": dict(interval="1M"),
            "unite absente": dict(interval=None),
            "niveau booleen": dict(entry=True, sl=0.9, tp=1.1, close=True),
            "long deja au-dela du TP": dict(close=47945.0),
            "long deja sous le SL": dict(close=47880.0),
            "short deja sous le TP": dict(event="ENTRY_SHORT", entry=47903.03, sl=47940.96, tp=47885.25, close=47880.0),
            "short deja au-dessus du SL": dict(event="ENTRY_SHORT", entry=47903.03, sl=47940.96, tp=47885.25, close=47945.0),
            "cours invalide": dict(close="abc"),
        }
        for nom, extra in cas.items():
            with self.subTest(nom):
                evt, erreur = mp.normaliser(alerte(**extra), T0)
                self.assertIsNone(evt)
                self.assertTrue(erreur)

    def test_sortie_sans_niveaux_acceptee(self):
        evt = normalise(event="SORTIE_LONG", entry=None, sl=None, tp=None)
        self.assertEqual((evt["type"], evt["sens"]), ("SORTIE", "LONG"))
        self.assertNotIn("entry", evt)


class StoreEtBridgeTests(unittest.TestCase):
    def test_store_dedoublonne_isole_les_marches_et_perime(self):
        store = mp.MicropulseStore()
        self.assertEqual(store.ingest(alerte(), now_ms=T0)[1]["duplicate"], False)
        self.assertEqual(store.ingest(alerte(), now_ms=T0 + 1000)[1]["duplicate"], True)
        store.ingest(alerte(tickerid="FOREXCOM:XAUUSD", entry=2400, sl=2390, tp=2420, close=2400), now_ms=T0)
        self.assertEqual([e["marche"] for e in store.read("BTCUSD", now_ms=T0 + 2000)[1]["events"]], ["BTC"])
        self.assertEqual([e["marche"] for e in store.read("XAUUSD", now_ms=T0 + 2000)[1]["events"]], ["GOLD"])
        self.assertEqual(store.read("BTCUSD", now_ms=T0 + mp.MAX_AGE_MS + 1)[1]["events"], [])
        self.assertEqual(store.read("NAS100")[0], 400)

    def test_heure_de_reception_du_worker_prime(self):
        store = mp.MicropulseStore()
        store.ingest(dict(alerte(), _received_ms=T0 - 10_000), now_ms=T0)
        self.assertEqual(store.read("BTCUSD", now_ms=T0)[1]["events"][0]["recu_ms"], T0 - 10_000)

    def test_bridge_http_route_micropulse_separee_du_plan_alin(self):
        import threading
        from http.server import ThreadingHTTPServer
        import urllib.request
        store = bridge.BridgeStore(INGEST, READ)
        serveur = ThreadingHTTPServer(("127.0.0.1", 0), bridge.make_handler(store))
        threading.Thread(target=serveur.serve_forever, daemon=True).start()
        base = f"http://127.0.0.1:{serveur.server_address[1]}"
        try:
            def poster(chemin, corps):
                req = urllib.request.Request(base + chemin, data=json.dumps(corps).encode(), method="POST",
                                             headers={"Content-Type": "application/json"})
                try:
                    with urllib.request.urlopen(req, timeout=5) as r:
                        return r.status, json.loads(r.read())
                except urllib.error.HTTPError as e:
                    return e.code, json.loads(e.read())

            def lire(symbole, jeton=READ):
                req = urllib.request.Request(base + "/bridge/micropulse?symbol=" + symbole,
                                             headers={"Authorization": "Bearer " + jeton})
                try:
                    with urllib.request.urlopen(req, timeout=5) as r:
                        return r.status, json.loads(r.read())
                except urllib.error.HTTPError as e:
                    return e.code, json.loads(e.read())

            self.assertEqual(poster("/ingest/" + "x" * 40, dict(alerte(), _received_ms=None))[0], 401)
            maintenant = int(__import__("time").time() * 1000)
            self.assertEqual(poster("/ingest/" + INGEST, dict(alerte(), _received_ms=maintenant))[0], 200)
            statut, corps = lire("BTCUSD")
            self.assertEqual((statut, len(corps["events"])), (200, 1))
            self.assertEqual(lire("XAUUSD")[1]["events"], [])
            self.assertEqual(lire("BTCUSD", jeton="y" * 40)[0], 401)
            # Le plan canonique ALIGN n'a rien reçu : BridgeStore est intact.
            self.assertFalse(store.read("BTCUSD")[1].get("ok"))
        finally:
            serveur.shutdown()

    def test_relais_micropulse_ne_fait_jamais_echouer_le_relais_alin(self):
        recus = []

        def ingest(message):
            recus.append(message)
            return 200, {"ok": True}

        boite = {"ok": True, "_http_status": 200, "events": [{"receivedAt": T0, "payload": alerte()}]}
        res = feeder.relay_micropulse_once(lambda s: boite if s == "BTCUSD" else {"ok": True, "_http_status": 200, "events": []}, ingest)
        self.assertEqual(res, {"BTCUSD": "ok", "XAUUSD": "empty"})
        self.assertEqual(recus[0]["_received_ms"], T0)
        panne = feeder.relay_micropulse_once(lambda s: {"ok": False, "_http_status": 404}, ingest)
        self.assertTrue(all(v.startswith("mailbox_http_") for v in panne.values()))
        self.assertFalse(feeder.relay_failed({"BTCUSD": "ok", "XAUUSD": "empty"}))   # Micropulse absent des verdicts ALIGN


class DecisionTests(unittest.TestCase):
    def test_entree_puis_doublon_puis_sortie(self):
        m = {}
        e1 = normalise()
        self.assertEqual(mp.decider(m, e1, T0 + 1000), (True, "entree"))
        mp.valider_envoi(m, e1, T0 + 1000)          # livrée sur Telegram
        self.assertEqual(mp.decider(m, e1, T0 + 2000), (False, "doublon"))
        e2 = normalise(bar_time="2026-12-13T18:01:00Z")
        self.assertEqual(mp.decider(m, e2, T0 + 60_000), (False, "deja_en_position"))
        s1 = normalise(recu_ms=T0 + 5 * 60_000, event="SORTIE_LONG", entry=None, sl=None, tp=None, bar_time="2026-12-13T18:05:00Z")
        self.assertEqual(mp.decider(m, s1, T0 + 5 * 60_000 + 1000), (True, "sortie"))
        self.assertNotIn("BTC|LONG", m["positions"])

    def test_entree_non_livree_n_ouvre_aucune_position(self):
        m = {}
        e1 = normalise()
        self.assertEqual(mp.decider(m, e1, T0 + 1000), (True, "entree"))     # envoi tenté... et refusé : valider_envoi jamais appelé
        sortie = normalise(recu_ms=T0 + 60_000, event="SORTIE_LONG", entry=None, sl=None, tp=None, bar_time="2026-12-13T18:01:00Z")
        self.assertEqual(mp.decider(m, sortie, T0 + 61_000), (False, "sortie_sans_entree"))   # pas de sortie orpheline
        self.assertEqual(mp.decider(m, e1, T0 + 2000), (False, "doublon"))                    # mais zéro renvoi de l'entrée

    def test_entree_inverse_ne_ecrase_pas_le_scalp_ouvert(self):
        m = {}
        long_ = normalise()
        mp.decider(m, long_, T0 + 1000); mp.valider_envoi(m, long_, T0 + 1000)
        short = normalise(event="ENTRY_SHORT", entry=47903.03, sl=47940.96, tp=47885.25, bar_time="2026-12-13T18:02:00Z",
                          recu_ms=T0 + 120_000)
        self.assertEqual(mp.decider(m, short, T0 + 121_000), (True, "entree"))
        mp.valider_envoi(m, short, T0 + 121_000)
        sortie_long = normalise(recu_ms=T0 + 200_000, event="SORTIE_LONG", entry=None, sl=None, tp=None, bar_time="2026-12-13T18:04:00Z")
        self.assertEqual(mp.decider(m, sortie_long, T0 + 201_000), (True, "sortie"))        # la sortie du LONG est bien annoncée
        sortie_short = normalise(recu_ms=T0 + 260_000, event="SORTIE_SHORT", entry=None, sl=None, tp=None, bar_time="2026-12-13T18:05:00Z")
        self.assertEqual(mp.decider(m, sortie_short, T0 + 261_000), (True, "sortie"))

    def test_sortie_sans_entree_annoncee_est_ignoree(self):
        s = normalise(event="SORTIE_SHORT", entry=None, sl=None, tp=None)
        self.assertEqual(mp.decider({}, s, T0 + 1000), (False, "sortie_sans_entree"))

    def test_evenement_trop_ancien_et_anti_rafale(self):
        vieux = normalise()
        self.assertEqual(mp.decider({}, vieux, T0 + mp.MAX_AGE_MS + 1), (False, "trop_ancien"))
        m = {}
        premiere = normalise()
        mp.decider(m, premiere, T0 + 1000); mp.valider_envoi(m, premiere, T0 + 1000)
        m["positions"].clear()   # sortie manquée : on garde l'anti-rafale
        proche = normalise(bar_time="2026-12-13T18:02:00Z", recu_ms=T0 + 120_000)
        self.assertEqual(mp.decider(m, proche, T0 + 121_000), (False, "trop_proche"))

    def test_marches_independants(self):
        m = {}
        btc = normalise()
        self.assertTrue(mp.decider(m, btc, T0 + 1000)[0]); mp.valider_envoi(m, btc, T0 + 1000)
        gold = normalise(tickerid="FOREXCOM:XAUUSD", entry=2400, sl=2390, tp=2420, close=2400)
        self.assertTrue(mp.decider(m, gold, T0 + 1000)[0])

    def test_memoire_bornee(self):
        m = {}
        for i in range(mp.VUS_MAX + 50):
            mp.decider(m, normalise(bar_time=f"b{i}"), T0 + 1000 + i)
        self.assertLessEqual(len(m["vus"]), mp.VUS_MAX)


class ContexteZonesTests(unittest.TestCase):
    @staticmethod
    def _faux(table):
        vide = (None, None, None, None, None, None, 20.0, 47905.0)
        return lambda bars: table.get(bars[0]["k"], vide)

    def _ctx(self, table, r=None, **evt_extra):
        r = {"prix": 47905.0, "b4h": [{"k": "H4"}], "b1h": [{"k": "H1"}], "b15": [{"k": "M15"}], "b5": [{"k": "M5"}]} if r is None else r
        with mock.patch.object(ab, "structure_fvg", side_effect=self._faux(table)):
            return ab.contexte_zones_micropulse(r, normalise(**evt_extra))

    def test_la_plus_grosse_fvg_qui_contient_l_entree_gagne(self):
        table = {"H4": (None, None, 47930.0, 47880.0, None, None, 80.0, 0), "H1": (47920.0, 47890.0, None, None, None, None, 30.0, 0)}
        self.assertEqual(self._ctx(table)["fvg"], {"ut": "H4", "bas": 47880.0, "haut": 47930.0})

    def test_fvg_qui_ne_contient_pas_l_entree_est_ignoree(self):
        table = {"H4": (None, None, 47990.0, 47950.0, None, None, 80.0, 0)}
        self.assertIsNone(self._ctx(table))

    def test_obstacle_entre_entree_et_tp_seulement_et_le_plus_proche(self):
        table = {"M15": (None, None, None, None, 47935.0, 47000.0, 20.0, 0), "M5": (None, None, None, None, 47915.0, 47000.0, 10.0, 0)}
        self.assertEqual(self._ctx(table)["obstacle"], {"ut": "M5", "niveau": 47915.0})
        hors = {"M15": (None, None, None, None, 48500.0, 47000.0, 20.0, 0)}      # plus haut au-delà du TP : pas un obstacle
        self.assertIsNone((self._ctx(hors) or {}).get("obstacle"))

    def test_short_utilise_le_dernier_plus_bas(self):
        table = {"M15": (None, None, None, None, 48500.0, 47890.0, 20.0, 0)}
        ctx = self._ctx(table, event="ENTRY_SHORT", entry=47903.03, sl=47940.96, tp=47885.25)
        self.assertEqual(ctx["obstacle"], {"ut": "M15", "niveau": 47890.0})

    def test_donnees_absentes_perimees_ou_sortie_donnent_none(self):
        self.assertIsNone(ab.contexte_zones_micropulse(None, normalise()))
        self.assertIsNone(ab.contexte_zones_micropulse({}, normalise()))
        self.assertIsNone(ab.contexte_zones_micropulse({"prix": 47905.0, "b4h": []}, normalise()))
        table = {"H4": (None, None, 47930.0, 47880.0, None, None, 80.0, 0)}
        loin = {"prix": 50000.0, "b4h": [{"k": "H4"}]}                          # données du bot à plus de 1 % de l'ENTRY
        self.assertIsNone(self._ctx(table, r=loin))
        sortie = normalise(event="SORTIE_LONG", entry=None, sl=None, tp=None)
        self.assertIsNone(ab.contexte_zones_micropulse({"prix": 47905.0, "b4h": [{"k": "H4"}]}, sortie))

    def test_erreur_de_calcul_ne_fait_pas_perdre_le_scalp(self):
        with mock.patch.object(ab, "structure_fvg", side_effect=RuntimeError("boom")):
            self.assertIsNone(ab.contexte_zones_micropulse({"prix": 47905.0, "b4h": [{}], "b15": [{}]}, normalise()))

    def test_vraies_bougies_fvg_haussiere_contenant_l_entree(self):
        """Sans simulation : une FVG verte non comblée (47 880 → 47 930) sur 20 bougies H4 contient l'ENTRY 47 903."""
        barres = [{"t": i, "o": 47870.0, "h": 47880.0, "l": 47860.0, "c": 47870.0} for i in range(20)]
        barres += [{"t": 20, "o": 47880.0, "h": 47975.0, "l": 47878.0, "c": 47970.0},
                   {"t": 21, "o": 47970.0, "h": 47980.0, "l": 47930.0, "c": 47975.0}]
        barres += [{"t": 22 + i, "o": 47975.0, "h": 47985.0, "l": 47965.0, "c": 47975.0} for i in range(6)]
        ctx = ab.contexte_zones_micropulse({"prix": 47905.0, "b4h": barres}, normalise())
        self.assertEqual((ctx["fvg"]["ut"], ctx["fvg"]["bas"], ctx["fvg"]["haut"]), ("H4", 47880.0, 47930.0))


class PositionRangeTests(unittest.TestCase):
    """Position de l'ENTRY dans le range M15 (dernier plus bas -> dernier plus haut) : information seulement."""

    @staticmethod
    def _ctx(haut, bas, **evt_extra):
        table = {"M15": (None, None, None, None, haut, bas, 20.0, 0)}
        vide = (None, None, None, None, None, None, 20.0, 0)
        r = {"prix": 47905.0, "b15": [{"k": "M15"}], "b5": [{"k": "M5"}]}
        with mock.patch.object(ab, "structure_fvg", side_effect=lambda bars: table.get(bars[0]["k"], vide)):
            return ab.contexte_zones_micropulse(r, normalise(**evt_extra))

    def _evt(self, haut, bas, **evt_extra):
        evt = normalise(**evt_extra)
        evt["contexte"] = self._ctx(haut, bas, **evt_extra)
        return evt

    def test_pourcentage_dans_le_range_m15(self):
        rng = self._ctx(48000.0, 47800.0)["range"]            # ENTRY 47 903,03 : (47903,03-47800)/200
        self.assertEqual((rng["ut"], rng["bas"], rng["haut"]), ("M15", 47800.0, 48000.0))
        self.assertAlmostEqual(rng["pct"], 51.515, places=2)

    def test_hors_range_ou_range_trop_etroit_ou_incoherent_ne_donne_rien(self):
        for nom, (haut, bas) in {"cassure haussiere": (47890.0, 47800.0), "cassure baissiere": (48100.0, 47910.0),
                                 "range minuscule": (47910.0, 47900.0), "bornes inversees": (47800.0, 48000.0),
                                 "bas nul": (48000.0, 0.0)}.items():
            with self.subTest(nom):
                self.assertIsNone((self._ctx(haut, bas) or {}).get("range"))

    def test_long_en_haut_du_range_est_signale_comme_defavorable(self):
        evt = self._evt(47910.0, 47850.0)                      # (47903,03-47850)/60 = 88 %
        self.assertEqual(mp.lignes_message(evt)[2], "⚠️ Haut du range (88 %)")
        self.assertEqual(mp.lignes_message(evt, True)[2], "⚠️ Top of range (88 %)")

    def test_long_en_bas_du_range_est_favorable_et_short_en_haut_aussi(self):
        evt = self._evt(48100.0, 47900.0)                      # 1,5 % -> bas
        self.assertEqual(mp.lignes_message(evt)[2], "✅ Bas du range (2 %)")
        short = self._evt(47910.0, 47850.0, event="ENTRY_SHORT", entry=47903.03, sl=47940.96, tp=47885.25)
        self.assertEqual(mp.lignes_message(short)[2], "✅ Haut du range (88 %)")
        short_bas = self._evt(48100.0, 47900.0, event="ENTRY_SHORT", entry=47903.03, sl=47940.96, tp=47885.25)
        self.assertEqual(mp.lignes_message(short_bas)[2], "⚠️ Bas du range (2 %)")

    def test_milieu_du_range_est_neutre(self):
        evt = self._evt(48000.0, 47800.0)
        self.assertEqual(mp.lignes_message(evt)[2], "➖ Milieu du range (52 %)")

    def test_sans_range_le_message_est_identique_a_avant(self):
        evt = normalise()
        self.assertEqual(len(mp.lignes_message(evt)), 7)
        self.assertFalse(any("range" in ligne.lower() for ligne in mp.lignes_message(evt)))
        sortie = normalise(event="SORTIE_LONG", entry=None, sl=None, tp=None)
        sortie["contexte"] = {"range": {"ut": "M15", "bas": 47800.0, "haut": 48000.0, "pct": 50.0}}
        self.assertFalse(any("range" in ligne.lower() for ligne in mp.lignes_message(sortie)))

    def test_le_detail_explique_la_place_restante_sans_ajouter_de_niveau(self):
        defavorable = self._evt(47910.0, 47850.0)
        fr = mp.detail_message(defavorable)
        self.assertIn("Range M15 47,850.00 – 47,910.00", fr)
        self.assertIn("contre le bord : seulement 6.97 pts jusqu'au haut du range", fr)
        self.assertIn("miettes", fr)
        en = mp.detail_message(defavorable, True)
        self.assertIn("against the edge: only 6.97 pts to the range high", en)
        favorable = self._evt(48100.0, 47900.0)
        self.assertIn("196.97 pts de place jusqu'au haut du range", mp.detail_message(favorable))
        milieu = mp.detail_message(self._evt(48000.0, 47800.0))
        self.assertIn("zone d'indécision", milieu)
        self.assertIn("ni un signal ni un niveau d'entrée", milieu)

    def test_range_seul_ne_cache_rien_et_ne_ressemble_pas_a_une_entree_align(self):
        evt = self._evt(47910.0, 47850.0)
        self.assertFalse(ab.est_entree("\n".join(mp.lignes_message(evt))))


class TelegramTests(unittest.TestCase):
    CANAUX = {"BTC": "-100123", "GOLD": "-100456"}

    def setUp(self):
        # Ces tests vérifient l'envoi et la chaîne Telegram. Le contrôle « niveaux du plan visuel + dollar »
        # est testé à part (test_micropulse_visuel.py) : ici il laisse passer l'évènement tel quel.
        patch = mock.patch.object(ab, "niveaux_visuels_micropulse", side_effect=lambda marche, evt, etat, maintenant=None: (evt, None))
        patch.start()
        self.addCleanup(patch.stop)

    def _lance(self, evts_par_marche, english=(), canaux=None, maintenant=None, gold_ouvert=True, etat=None, livre=True):
        etat = etat if etat is not None else {}
        etat.update({"canaux_marche": dict(self.CANAUX if canaux is None else canaux), "canal": "", "details_msg": {}})
        envois = []

        def faux_http(url, data=None, *args, **kwargs):
            envois.append(dict(urllib.parse.parse_qsl(data.decode())))
            return {"ok": True, "result": {"message_id": len(envois)}} if livre else {"ok": False, "description": "boom"}

        lecteur = lambda marche: evts_par_marche.get(marche, [])
        with mock.patch.object(ab, "http_json", side_effect=faux_http), \
             mock.patch.object(ab, "TELEGRAM_PULL_MODE", True), \
             mock.patch.object(ab, "DERNIER_ETAT", etat), \
             mock.patch.object(ab, "TOKEN", "test-token"), \
             mock.patch.object(ab, "TELEGRAM_HTML", True), \
             mock.patch.object(ab, "LANG_EN", set(english)), \
             mock.patch.object(ab, "cme_ouvert", return_value=gold_ouvert), \
             mock.patch.object(ab, "boutons_chaine_marche", return_value='{"inline_keyboard": []}'):
            n = ab.diffuser_micropulse(etat, now=(maintenant or T0 / 1000 + 5), lecteur=lecteur)
        return n, envois, etat

    @staticmethod
    def _plat(envoi):
        return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", "", envoi["text"]))

    @mock.patch.object(ab, "LECTURE_ANCIENNE_ACTIVE", True)      # ancien moteur : mécanisme gardé, éteint en service
    def test_btc_arrive_dans_la_chaine_btc_avec_ses_niveaux_et_etiquette(self):
        n, envois, _ = self._lance({"BTC": [normalise()]})
        self.assertEqual((n, [e["chat_id"] for e in envois]), (1, ["-100123"]))
        texte = self._plat(envois[0])
        for attendu in ("🟢 ENTRÉE LONG", "SCALP · BTC", "📡 Micropulse", "ENTRY : 47,903.03", "SL : 47,885.25", "TP : 47,940.96", "R:R 1:2.1"):
            self.assertIn(attendu, texte)
        self.assertNotIn("ENTRY READY", texte.upper())
        self.assertNotIn("Je prends cette position", json.dumps(envois[0]))

    @mock.patch.object(ab, "LECTURE_ANCIENNE_ACTIVE", True)      # ancien moteur : mécanisme gardé, éteint en service
    def test_message_epure_et_savoir_plus_au_dessus(self):
        """Demande d'Adel (13 déc.) : épuré, simple, efficace ; ENTRY / SL / TP en majuscules (gras) ; le reste derrière « Savoir plus »."""
        n, envois, etat = self._lance({"BTC": [normalise(event="ENTRY_SHORT", entry=47903.03, sl=47940.96, tp=47885.25)]})
        self.assertEqual(n, 1)
        texte = self._plat(envois[0])
        self.assertIn("🔴 ENTRÉE SHORT", texte)
        for banni in ("pas ALIGN", "pas le plan", "Risque élevé", "Scalp M1"):
            self.assertNotIn(banni, texte)             # l'explication n'encombre plus le message
        self.assertNotIn("ALIGN", texte)
        visible = envois[0]["text"].split("<blockquote")[0]       # le rappel de risque obligatoire est replié, pas visible
        self.assertEqual(len([l for l in visible.split("\n") if l.strip() and "━" not in l]), 7)
        self.assertRegex(envois[0]["text"], r"<b>🎯 ENTRY :</b> <b>47,903\.03</b>")
        self.assertRegex(envois[0]["text"], r"<b>🛑 SL :</b> <b>47,940\.96</b>")
        self.assertRegex(envois[0]["text"], r"<b>💰 TP :</b> <b>47,885\.25</b>")
        clavier = json.loads(envois[0]["reply_markup"])["inline_keyboard"]
        bouton = clavier[0][0]                         # « Savoir plus » est le bouton du HAUT
        self.assertEqual(bouton["text"], "🧠 Savoir plus BTC")
        cle = bouton["url"].rsplit("_", 1)[1]
        fiche = etat["details_msg"][cle]
        self.assertEqual(fiche["m"], "BTC")
        self.assertIn("Pas le plan ALIGN", fiche["fr"])
        self.assertIn("Risque élevé", fiche["fr"])
        self.assertIn("Not the ALIGN plan", fiche["en"])
        self.assertNotIn("Je prends cette position", json.dumps(envois[0]))
        # Le titre « ENTRÉE SHORT » du scalp n'est PAS une entrée ALIGN : ni son, ni coach, ni position suivie.
        lignes = mp.lignes_message(normalise(event="ENTRY_SHORT", entry=47903.03, sl=47940.96, tp=47885.25))
        brut = "\n".join(lignes)
        self.assertFalse(ab.est_entree(brut))
        self.assertFalse(ab._telegram_position_attendue(brut))
        self.assertIsNone(ab.titre_notification(brut))
        self.assertEqual(envois[0].get("disable_notification"), "true")

    @mock.patch.object(ab, "LECTURE_ANCIENNE_ACTIVE", True)      # ancien moteur : mécanisme gardé, éteint en service
    def test_clic_savoir_plus_ouvre_le_detail_du_scalp_clique(self):
        """Le bouton ouvre le détail de CE scalp (et pas celui d'un autre) : « pas le plan ALIGN », risque, ce qu'il faut faire."""
        etat = {}
        n, envois, etat = self._lance({"BTC": [normalise()]}, etat=etat)
        url = json.loads(envois[0]["reply_markup"])["inline_keyboard"][0][0]["url"]
        self.assertLessEqual(len(url.split("?start=")[1]), 64)          # limite Telegram du paramètre start
        reponses = []
        upd = {"update_id": 9001, "message": {"message_id": 1, "text": "/start " + url.split("?start=", 1)[1],
                                              "chat": {"id": 42, "type": "private"}, "from": {"id": 42}}}
        with mock.patch.object(ab, "_envoi_sur", side_effect=lambda cid, **kw: reponses.append(kw)), \
             mock.patch.object(ab, "journal_ajouter"):
            try:
                ab.traiter(etat, {"42"}, [upd])
            except Exception:
                pass
        self.assertTrue(reponses)
        self.assertIn("Pas le plan ALIGN", reponses[0]["text"])
        self.assertIn("Risque élevé", reponses[0]["text"])
        self.assertIn("tu places l'ordre toi-même", reponses[0]["text"])

    @mock.patch.object(ab, "LECTURE_ANCIENNE_ACTIVE", True)      # ancien moteur : mécanisme gardé, éteint en service
    def test_savoir_plus_de_la_sortie(self):
        etat = {}
        self._lance({"BTC": [normalise()]}, etat=etat)
        sortie = normalise(recu_ms=T0 + 15_000, event="SORTIE_LONG", entry=None, sl=None, tp=None, bar_time="2026-12-13T18:03:00Z")
        n, envois, etat = self._lance({"BTC": [sortie]}, etat=etat, maintenant=T0 / 1000 + 20)
        self.assertEqual(n, 1)
        self.assertTrue(self._plat(envois[0]).startswith("🏁 SORTIE LONG"))
        bouton = json.loads(envois[0]["reply_markup"])["inline_keyboard"][0][0]
        self.assertEqual(bouton["text"], "🧠 Savoir plus BTC")
        fiche = etat["details_msg"][bouton["url"].rsplit("_", 1)[1]]
        self.assertIn("Micropulse dit que le scalp LONG", fiche["fr"])

    # ── Contexte de zone (13 déc. : « Avertir seulement ») : un scalp en FVG est annoncé tel quel, avec un avertissement ──
    @staticmethod
    def _r_zone(**extra):
        r = {"prix": 47905.0, "b4h": [{"k": "H4"}], "b1h": [{"k": "H1"}], "b15": [{"k": "M15"}], "b5": [{"k": "M5"}]}
        r.update(extra)
        return r

    @staticmethod
    def _faux_structure(table):
        sans_zone = (None, None, None, None, None, None, 20.0, 47905.0)
        return lambda bars: table.get(bars[0]["k"], sans_zone)

    @mock.patch.object(ab, "LECTURE_ANCIENNE_ACTIVE", True)      # ancien moteur : mécanisme gardé, éteint en service
    def test_entree_dans_une_fvg_h4_avertit_sans_rien_cacher(self):
        table = {"H4": (None, None, 47930.0, 47880.0, 48100.0, 47500.0, 80.0, 47905.0),
                 "M15": (None, None, None, None, 47925.0, 47850.0, 20.0, 47905.0)}
        with mock.patch.object(ab, "structure_fvg", side_effect=self._faux_structure(table)), \
             mock.patch.dict(ab.DERNIERS, {"BTC": self._r_zone()}, clear=False):
            n, envois, etat = self._lance({"BTC": [normalise()]})
        self.assertEqual(n, 1)
        texte = self._plat(envois[0])
        self.assertIn("⚠️ Dans une FVG H4", texte)
        for attendu in ("🟢 ENTRÉE LONG", "ENTRY : 47,903.03", "SL : 47,885.25", "TP : 47,940.96", "📡 Micropulse"):
            self.assertIn(attendu, texte)                       # le signal n'est ni filtré ni modifié
        visible = envois[0]["text"].split("<blockquote")[0]
        self.assertEqual(len([l for l in visible.split("\n") if l.strip() and "━" not in l]), 9)     # 7 lignes + l'avertissement + le range
        self.assertIn("⚠️ Haut du range (71 %)", visible)                                          # LONG à 71 % du range M15 : contre le bord
        self.assertIn("📡 Micropulse", visible)                                                    # l'étiquette de source reste visible
        self.assertFalse(ab.est_entree("\n".join(mp.lignes_message(normalise()))))
        bouton = json.loads(envois[0]["reply_markup"])["inline_keyboard"][0][0]
        fiche = etat["details_msg"][bouton["url"].rsplit("_", 1)[1]]
        self.assertIn("FVG H4 (47,880.00 – 47,930.00)", fiche["fr"])
        self.assertIn("🚧 Obstacle avant ton TP : plus haut M15 à 47,925.00", fiche["fr"])
        self.assertIn("ni un signal ni un niveau d'entrée", fiche["fr"])
        self.assertIn("inside the H4 FVG (47,880.00 – 47,930.00)", fiche["en"])
        self.assertIn("Obstacle before your TP: M15 swing high at 47,925.00", fiche["en"])

    @mock.patch.object(ab, "LECTURE_ANCIENNE_ACTIVE", True)      # ancien moteur : mécanisme gardé, éteint en service
    def test_range_seul_est_visible_sur_la_chaine_et_garde_l_etiquette_micropulse(self):
        table = {"M15": (None, None, None, None, 47910.0, 47850.0, 20.0, 47905.0)}
        with mock.patch.object(ab, "structure_fvg", side_effect=self._faux_structure(table)), \
             mock.patch.dict(ab.DERNIERS, {"BTC": self._r_zone()}, clear=False):
            n, envois, etat = self._lance({"BTC": [normalise()]})
            _n, envois_en, _e = self._lance({"BTC": [normalise()]}, english=("-100123",))
        self.assertEqual(n, 1)
        visible = envois[0]["text"].split("<blockquote")[0]
        self.assertIn("⚠️ Haut du range (88 %)", visible)
        self.assertIn("📡 Micropulse", visible)
        self.assertNotIn("FVG", envois[0]["text"])
        self.assertIn("⚠️ Top of range (88 %)", envois_en[0]["text"])
        bouton = json.loads(envois[0]["reply_markup"])["inline_keyboard"][0][0]
        fiche = etat["details_msg"][bouton["url"].rsplit("_", 1)[1]]
        self.assertIn("jusqu'au haut du range", fiche["fr"])

    @mock.patch.object(ab, "LECTURE_ANCIENNE_ACTIVE", True)      # ancien moteur : mécanisme gardé, éteint en service
    def test_sans_donnees_de_zone_le_message_est_identique(self):
        n_ref, envois_ref, _ = self._lance({"BTC": [normalise()]})
        with mock.patch.dict(ab.DERNIERS, {"BTC": {"prix": 47905.0}}, clear=False):
            n, envois, _ = self._lance({"BTC": [normalise()]})
        self.assertEqual((n, envois[0]["text"]), (n_ref, envois_ref[0]["text"]))
        self.assertNotIn("FVG", envois[0]["text"])

    @mock.patch.object(ab, "LECTURE_ANCIENNE_ACTIVE", True)      # ancien moteur : mécanisme gardé, éteint en service
    def test_zone_d_un_autre_marche_n_est_jamais_utilisee(self):
        table = {"H4": (None, None, 47930.0, 47880.0, None, None, 80.0, 47905.0)}
        with mock.patch.object(ab, "structure_fvg", side_effect=self._faux_structure(table)), \
             mock.patch.dict(ab.DERNIERS, {"GOLD": self._r_zone()}, clear=False):
            n, envois, _ = self._lance({"BTC": [normalise()]})
        self.assertNotIn("FVG", envois[0]["text"])               # les bougies GOLD ne servent jamais au scalp BTC

    @mock.patch.object(ab, "LECTURE_ANCIENNE_ACTIVE", True)      # ancien moteur : mécanisme gardé, éteint en service
    def test_chaine_anglaise_avertit_aussi(self):
        table = {"H1": (47930.0, 47880.0, None, None, None, None, 30.0, 47905.0)}
        with mock.patch.object(ab, "structure_fvg", side_effect=self._faux_structure(table)), \
             mock.patch.dict(ab.DERNIERS, {"BTC": self._r_zone()}, clear=False):
            n, envois, _ = self._lance({"BTC": [normalise()]}, english=("-100123",))
        self.assertIn("⚠️ Inside an H1 FVG", self._plat(envois[0]))

    def test_sortie_n_a_pas_d_avertissement_de_zone(self):
        evt = dict(normalise(recu_ms=T0 + 15_000, event="SORTIE_LONG", entry=None, sl=None, tp=None,
                             bar_time="2026-12-13T18:03:00Z"),
                   contexte={"fvg": {"ut": "H4", "bas": 1.0, "haut": 2.0}, "obstacle": None})
        self.assertNotIn("FVG", "\n".join(mp.lignes_message(evt)))

    @mock.patch.object(ab, "LECTURE_ANCIENNE_ACTIVE", True)      # ancien moteur : mécanisme gardé, éteint en service
    def test_gold_isole_de_btc(self):
        gold = normalise(tickerid="FOREXCOM:XAUUSD", event="ENTRY_SHORT", entry=2400, sl=2410, tp=2380, close=2400)
        n, envois, _ = self._lance({"GOLD": [gold]})
        self.assertEqual([e["chat_id"] for e in envois], ["-100456"])
        self.assertIn("GOLD", self._plat(envois[0]))
        self.assertIn("🔴 ENTRÉE SHORT", self._plat(envois[0]))
        self.assertIn("SCALP · GOLD", self._plat(envois[0]))
        self.assertIn("📡 Micropulse", self._plat(envois[0]))
        self.assertEqual(json.loads(envois[0]["reply_markup"])["inline_keyboard"][0][0]["text"], "🧠 Savoir plus GOLD")

    def test_un_evenement_btc_ne_part_jamais_dans_la_chaine_gold(self):
        # Même si le lecteur renvoie par erreur un évènement BTC pour GOLD : il est refusé (marché ≠ marché du lecteur).
        n, envois, etat = self._lance({"GOLD": [normalise()]})
        self.assertEqual((n, envois), (0, []))   # un envoi refusé par la garde n'est jamais compté comme envoyé
        # Première couche : l'évènement étranger est écarté avant toute décision (rien n'est mémorisé « vu »).
        self.assertEqual(etat.get("micropulse", {}).get("vus", []), [])

    def test_echec_telegram_non_compte(self):
        etat = {"canaux_marche": dict(self.CANAUX), "canal": "", "details_msg": {}}
        with mock.patch.object(ab, "http_json", return_value={"ok": False, "description": "boom"}), \
             mock.patch.object(ab, "TELEGRAM_PULL_MODE", True), mock.patch.object(ab, "DERNIER_ETAT", etat), \
             mock.patch.object(ab, "TOKEN", "test-token"), mock.patch.object(ab, "TELEGRAM_HTML", True), \
             mock.patch.object(ab, "LANG_EN", set()), mock.patch.object(ab, "cme_ouvert", return_value=True):
            n = ab.diffuser_micropulse(etat, now=T0 / 1000 + 5, lecteur=lambda m: [normalise()] if m == "BTC" else [])
        self.assertEqual(n, 0)

    def test_entree_refusee_par_telegram_pas_de_sortie_orpheline(self):
        etat = {}
        n, _, _ = self._lance({"BTC": [normalise()]}, etat=etat, livre=False)
        self.assertEqual(n, 0)
        sortie = normalise(recu_ms=T0 + 15_000, event="SORTIE_LONG", entry=None, sl=None, tp=None, bar_time="2026-12-13T18:03:00Z")
        n2, envois, _ = self._lance({"BTC": [sortie]}, etat=etat, maintenant=T0 / 1000 + 20)
        self.assertEqual((n2, envois), (0, []))

    @mock.patch.object(ab, "LECTURE_ANCIENNE_ACTIVE", True)      # ancien moteur : mécanisme gardé, éteint en service
    def test_entree_inverse_ne_fait_pas_perdre_la_sortie_du_long(self):
        etat = {}
        short = normalise(event="ENTRY_SHORT", entry=47903.03, sl=47940.96, tp=47885.25, bar_time="2026-12-13T18:01:00Z", recu_ms=T0 + 6_000)
        sortie_long = normalise(recu_ms=T0 + 12_000, event="SORTIE_LONG", entry=None, sl=None, tp=None, bar_time="2026-12-13T18:02:00Z")
        n, envois, _ = self._lance({"BTC": [normalise(), short, sortie_long]}, etat=etat, maintenant=T0 / 1000 + 15)
        self.assertEqual(n, 3)
        titres = [self._plat(e) for e in envois]
        self.assertIn("🟢 ENTRÉE LONG", titres[0]); self.assertIn("🔴 ENTRÉE SHORT", titres[1]); self.assertIn("🏁 SORTIE LONG", titres[2])

    def _lance_429(self, etat):
        """Premier envoi refusé par Telegram (429) : le message part dans la file de reprise."""
        def faux_429(url, data=None, *a, **k):
            raise Exception("HTTP Error 429: Too Many Requests: retry after 30")
        etat.update({"canaux_marche": dict(self.CANAUX), "canal": "", "details_msg": {}})
        with mock.patch.object(ab, "http_json", side_effect=faux_429), \
             mock.patch.dict(ab._ETAT_COURANT, {"etat": etat}), \
             mock.patch.object(ab, "TELEGRAM_PULL_MODE", True), mock.patch.object(ab, "DERNIER_ETAT", etat), \
             mock.patch.object(ab, "TOKEN", "test-token"), mock.patch.object(ab, "TELEGRAM_HTML", True), \
             mock.patch.object(ab, "LANG_EN", set()), mock.patch.object(ab, "cme_ouvert", return_value=True), \
             mock.patch.object(ab, "boutons_chaine_marche", return_value='{"inline_keyboard": []}'):
            return ab.diffuser_micropulse(etat, now=T0 / 1000 + 5, lecteur=lambda m: [normalise()] if m == "BTC" else [])

    def _reprise(self, etat, maintenant):
        envois = []
        def faux_ok(url, data=None, *a, **k):
            envois.append(dict(urllib.parse.parse_qsl(data.decode())))
            return {"ok": True, "result": {"message_id": 1}}
        with mock.patch.object(ab, "http_json", side_effect=faux_ok), \
             mock.patch.object(ab, "TELEGRAM_PULL_MODE", True), mock.patch.object(ab, "DERNIER_ETAT", etat), \
             mock.patch.object(ab, "TOKEN", "test-token"), mock.patch.object(ab, "TELEGRAM_HTML", True), \
             mock.patch.object(ab, "LANG_EN", set()):
            n = ab.traiter_file_telegram(etat, maintenant=maintenant)
        return n, envois

    @mock.patch.object(ab, "LECTURE_ANCIENNE_ACTIVE", True)      # ancien moteur : mécanisme gardé, éteint en service
    def test_entree_mise_en_file_par_un_429_est_livree_puis_ouvre_le_scalp(self):
        ab.TELEGRAM_RETRY_UNTIL.clear()
        etat = {}
        self.assertEqual(self._lance_429(etat), 0)
        self.assertEqual(len(etat["telegram_outbox"]), 1)
        self.assertEqual(etat["telegram_outbox"][0]["micropulse"]["marche"], "BTC")
        ab.TELEGRAM_RETRY_UNTIL.clear()
        n, envois = self._reprise(etat, T0 / 1000 + 20)          # 15 s après : encore frais
        self.assertEqual((n, [e["chat_id"] for e in envois]), (1, ["-100123"]))
        self.assertIn("ENTRÉE LONG", self._plat(envois[0]))
        self.assertIn("Savoir plus BTC", envois[0]["reply_markup"])       # le bouton survit à la mise en file (429)
        self.assertIn("BTC|LONG", etat["micropulse"]["positions"])   # livrée : le scalp est ouvert, sa sortie sera annoncée
        for champ in ("micropulse_channel_chat_id", "micropulse_market", "micropulse_evt"):
            self.assertIsNone(getattr(ab.TELEGRAM_PULL_CONTEXT, champ, None))   # contexte restauré

    def test_entree_en_file_trop_vieille_n_est_jamais_livree(self):
        ab.TELEGRAM_RETRY_UNTIL.clear()
        etat = {}
        self._lance_429(etat)
        ab.TELEGRAM_RETRY_UNTIL.clear()
        n, envois = self._reprise(etat, T0 / 1000 + 400)         # > 3 min : le prix a bougé
        self.assertEqual((n, envois, etat["telegram_outbox"]), (0, [], []))
        self.assertNotIn("BTC|LONG", (etat.get("micropulse") or {}).get("positions", {}))

    @mock.patch.object(ab, "LECTURE_ANCIENNE_ACTIVE", True)      # ancien moteur : mécanisme gardé, éteint en service
    def test_sortie_pendant_la_mise_en_file_annule_l_entree_en_attente(self):
        ab.TELEGRAM_RETRY_UNTIL.clear()
        etat = {}
        self._lance_429(etat)
        self.assertEqual(len(etat["telegram_outbox"]), 1)
        sortie = normalise(recu_ms=T0 + 10_000, event="SORTIE_LONG", entry=None, sl=None, tp=None, bar_time="2026-12-13T18:02:00Z")
        n, envois, _ = self._lance({"BTC": [sortie]}, etat=etat, maintenant=T0 / 1000 + 12)
        self.assertEqual((n, envois), (0, []))
        self.assertEqual(etat["telegram_outbox"], [])             # l'entrée en attente est annulée : jamais livrée après sa sortie
        ab.TELEGRAM_RETRY_UNTIL.clear()
        self.assertEqual(self._reprise(etat, T0 / 1000 + 20), (0, []))
        n2, envois2, _ = self._lance({"BTC": [sortie]}, etat=etat, maintenant=T0 / 1000 + 25)   # et la sortie n'est pas rejouée
        self.assertEqual((n2, envois2), (0, []))

    def test_pas_de_chaine_marche_pas_de_repli(self):
        n, envois, _ = self._lance({"BTC": [normalise()]}, canaux={})
        self.assertEqual((n, envois), (0, []))

    @mock.patch.object(ab, "LECTURE_ANCIENNE_ACTIVE", True)      # ancien moteur : mécanisme gardé, éteint en service
    def test_gold_ferme_rien_envoye_mais_btc_oui(self):
        gold = normalise(tickerid="FOREXCOM:XAUUSD", entry=2400, sl=2390, tp=2420, close=2400)
        n, envois, _ = self._lance({"GOLD": [gold], "BTC": [normalise()]}, gold_ouvert=False)
        self.assertEqual([e["chat_id"] for e in envois], ["-100123"])

    @mock.patch.object(ab, "LECTURE_ANCIENNE_ACTIVE", True)      # ancien moteur : mécanisme gardé, éteint en service
    def test_chaine_anglaise(self):
        n, envois, _ = self._lance({"BTC": [normalise()]}, english={"-100123"})
        texte = self._plat(envois[0])
        self.assertIn("🟢 ENTRY LONG", texte)
        self.assertIn("SCALP · BTC", texte)
        self.assertIn("📡 Micropulse", texte)
        self.assertNotIn("ENTRÉE", texte)
        self.assertNotIn("ALIGN", texte)
        bouton = json.loads(envois[0]["reply_markup"])["inline_keyboard"][0][0]
        self.assertEqual(bouton["text"], "🧠 Learn more BTC")

    def test_zero_doublon_entre_deux_passages(self):
        etat = {}
        evt = normalise()
        self._lance({"BTC": [evt]}, etat=etat)
        n2, envois2, _ = self._lance({"BTC": [evt]}, etat=etat, maintenant=T0 / 1000 + 10)
        self.assertEqual((n2, envois2), (0, []))

    @mock.patch.object(ab, "LECTURE_ANCIENNE_ACTIVE", True)      # ancien moteur : mécanisme gardé, éteint en service
    def test_sortie_envoyee_apres_entree_seulement(self):
        etat = {}
        sortie = normalise(recu_ms=T0 + 15_000, event="SORTIE_LONG", entry=None, sl=None, tp=None, bar_time="2026-12-13T18:03:00Z")
        n0, _, _ = self._lance({"BTC": [sortie]}, etat=etat)
        self.assertEqual(n0, 0)
        self._lance({"BTC": [normalise()]}, etat=etat)
        sortie2 = normalise(recu_ms=T0 + 15_000, event="SORTIE_LONG", entry=None, sl=None, tp=None, bar_time="2026-12-13T18:04:00Z")
        n1, envois, _ = self._lance({"BTC": [sortie2]}, etat=etat, maintenant=T0 / 1000 + 20)
        self.assertEqual(n1, 1)
        self.assertIn("🏁 SORTIE LONG", self._plat(envois[0]))

    def test_envoi_hors_chaine_du_marche_refuse(self):
        etat = {"canaux_marche": dict(self.CANAUX), "canal": ""}
        texte = "\n".join(mp.lignes_message(normalise()))
        with mock.patch.object(ab, "TELEGRAM_PULL_MODE", True), mock.patch.object(ab, "DERNIER_ETAT", etat), \
             mock.patch.object(ab, "http_json") as http:
            self.assertFalse(ab._telegram_envoyer_micropulse(etat, "-100456", texte, "BTC").get("ok"))   # chaîne GOLD pour BTC
            self.assertFalse(ab._telegram_envoyer_micropulse(etat, "42", texte, "BTC").get("ok"))        # chat privé
            http.assert_not_called()

    def test_envoi_micropulse_ne_ressemble_jamais_a_une_entree_alin(self):
        etat = {"canaux_marche": dict(self.CANAUX), "canal": ""}
        base = "\n".join(mp.lignes_message(normalise()))
        with mock.patch.object(ab, "TELEGRAM_PULL_MODE", True), mock.patch.object(ab, "DERNIER_ETAT", etat), \
             mock.patch.object(ab, "http_json") as http:
            for prefixe in ("🟢 BTC - LONG\n", "J'ENTRE MAINTENANT\n", "ENTRY READY\n", "POSITION ALIGN\n"):
                with self.subTest(prefixe):
                    self.assertFalse(ab._telegram_envoyer_micropulse(etat, "-100123", prefixe + base, "BTC").get("ok"))
            http.assert_not_called()

    def test_garde_refuse_sans_etiquette_et_refuse_un_vrai_entry_ready(self):
        etat = {"canaux_marche": dict(self.CANAUX), "canal": ""}
        ctx = ab.TELEGRAM_PULL_CONTEXT
        with mock.patch.object(ab, "TELEGRAM_PULL_MODE", True), mock.patch.object(ab, "DERNIER_ETAT", etat):
            ctx.micropulse_channel_chat_id, ctx.micropulse_market = "-100123", "BTC"
            try:
                base = "\n".join(mp.lignes_message(normalise()))
                params = lambda t: {"chat_id": "-100123", "text": t}
                self.assertTrue(ab._telegram_sortant_autorise("sendMessage", params(base)))
                self.assertFalse(ab._telegram_sortant_autorise("sendMessage", params(base.replace("Micropulse", "ALIGN"))))
                self.assertFalse(ab._telegram_sortant_autorise("sendMessage", params(base + "\nENTRY READY")))
                self.assertFalse(ab._telegram_sortant_autorise("sendMessage", params(base.replace("· BTC", "· GOLD"))))
                self.assertFalse(ab._telegram_sortant_autorise("sendMessage", {"chat_id": "-100456", "text": base}))
            finally:
                ctx.micropulse_channel_chat_id, ctx.micropulse_market = None, None
        # Hors contexte Micropulse : le même texte est bloqué.
        with mock.patch.object(ab, "TELEGRAM_PULL_MODE", True), mock.patch.object(ab, "DERNIER_ETAT", etat):
            self.assertFalse(ab._telegram_sortant_autorise("sendMessage", {"chat_id": "-100123", "text": base}))

    def test_lecture_bridge_sans_configuration_ne_fait_rien(self):
        with mock.patch.object(ab, "ALIGN_TV_API_URL", ""), mock.patch.object(ab, "ALIGN_TV_READ_TOKEN", ""):
            self.assertEqual(ab.lire_micropulse("BTC"), [])
        with mock.patch.object(ab, "ALIGN_TV_API_URL", "http://127.0.0.1:1"), mock.patch.object(ab, "ALIGN_TV_READ_TOKEN", READ):
            self.assertEqual(ab.lire_micropulse("BTC"), [])   # bridge injoignable : vide, jamais d'exception


if __name__ == "__main__":
    unittest.main()
