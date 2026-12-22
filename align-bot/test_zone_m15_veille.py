"""zone à attendre « veille » : le plan Pine est valide mais NON confirmé (score < 60, retournement…).

Le bridge publie alors UNIQUEMENT la zone et le sens (jamais Entry/SL/TP) ; le détecteur la lit en fail-closed ;
le message Telegram dit « 📍 Zone à attendre : bas → haut • plan <sens> non confirmé ».
Aucun seuil de confirmation n'est modifié ; BTC et GOLD restent séparés.
"""
from __future__ import annotations

import json
import sys
import types
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.modules.setdefault("websockets", types.SimpleNamespace(connect=None))

import align_bot as ab
import align_fast_detector as detector
from align_tv_bridge import BridgeStore, _zone_watch_plan
from test_align_fast_detector import bridge_payload
from test_align_tv_bridge import BASE_MS, INGEST, valid_payload


def _wait_payload(**extra):
    payload = valid_payload(timeframe="M15")
    payload.update({
        "signal": "WAIT",
        "verdict": "AUCUNE ENTRÉE : configuration insuffisante",
        "confirmed": False,
        "long_score": 20,
        "short_score": 10,
    })
    payload.update(extra)
    return payload


class BridgeZoneWatchTests(unittest.TestCase):
    def setUp(self):
        self.store = BridgeStore(INGEST, READ := "b" * 64)

    def robot(self, payload):
        status, result = self.store.ingest(payload, INGEST, BASE_MS)
        self.assertEqual(status, 200, result)
        return self.store.read("BTCUSD", BASE_MS)[1]["snapshots"]["M15"]["robotV12"]

    def test_score_bas_publie_la_zone_sans_aucun_niveau_ni_candidat(self):
        robot = self.robot(_wait_payload())
        self.assertIsNone(robot.get("candidatePlan"))
        self.assertEqual(robot["signal"], "WAIT")
        self.assertIsNone(robot["entry"])
        watch = robot["zoneWatch"]
        self.assertEqual(watch["direction"], "LONG")
        self.assertEqual((watch["entryZoneLow"], watch["entryZoneHigh"]), (99.0, 101.0))
        self.assertIs(watch["confirmed"], False)
        # Jamais Entry / SL / TP dans la zone de veille : seulement la zone, le sens et la ligne blanche (niveau de décision).
        self.assertEqual(set(watch), {"direction", "entryZoneLow", "entryZoneHigh", "entryDecision", "planTimeframe", "confirmed"})
        self.assertTrue(watch["entryZoneLow"] < watch["entryDecision"] < watch["entryZoneHigh"])

    def test_short_deduit_de_la_geometrie_du_plan(self):
        robot = self.robot(_wait_payload(entry=100.0, sl=105.0, tp1=90.0, tp2=85.0, long_score=5, short_score=15))
        self.assertEqual(robot["zoneWatch"]["direction"], "SHORT")

    def test_verdicts_qui_interdisent_le_plan_ne_publient_aucune_zone(self):
        for verdict in ("PLAN INVALIDÉ : aucune entrée sur ce plan",
                        "TP1 ATTEINT : ne pas entrer sur ce plan",
                        "AUCUNE ENTRÉE : risque ou gain/risque insuffisant",
                        "AUCUN PLAN FIGÉ"):
            with self.subTest(verdict=verdict):
                self.assertIsNone(self.robot(_wait_payload(verdict=verdict)).get("zoneWatch"))

    def test_prix_hors_plan_ne_publie_aucune_zone(self):
        for prix in (94.0, 111.0):          # sous le SL / au-delà du TP1 d'un plan LONG
            with self.subTest(prix=prix):
                self.assertIsNone(self.robot(_wait_payload(price=prix)).get("zoneWatch"))

    def test_donnees_incompletes_ou_incoherentes_ne_publient_aucune_zone(self):
        cas = {
            "zone absente": dict(entryZoneLow=None, entryZoneHigh=None, entryDecision=None),
            "tp2 absent": dict(tp2=None),
            "entree hors zone": dict(entry=120.0),
            "stop dans la zone": dict(sl=99.5),
            "geometrie inversee": dict(sl=105.0, tp1=110.0),
            "unite de validation incoherente": dict(entryTimeframe="M1"),
        }
        for nom, extra in cas.items():
            with self.subTest(nom):
                payload = _wait_payload(**extra)
                status, result = self.store.ingest(payload, INGEST, BASE_MS)
                if status == 200:
                    robot = self.store.read("BTCUSD", BASE_MS)[1]["snapshots"]["M15"]["robotV12"]
                    self.assertIsNone(robot.get("zoneWatch"), nom)

    def test_fonction_pure_refuse_les_valeurs_non_positives(self):
        self.assertIsNotNone(_zone_watch_plan(100, 95, 110, 115, 99, 101, 100, 100, ""))
        self.assertIsNone(_zone_watch_plan(100, 95, 110, 115, 99, 101, 100, 0, ""))
        self.assertIsNone(_zone_watch_plan(100, 95, 110, 115, 99, 101, None, 100, ""))


class DetectorZoneWatchTests(unittest.TestCase):
    @staticmethod
    def watch(**extra):
        base = {"direction": "LONG", "entryZoneLow": 99.0, "entryZoneHigh": 101.0,
                "planTimeframe": "M15", "confirmed": False}
        base.update(extra)
        return base

    def fetch(self, payload):
        response = mock.MagicMock()
        response.__enter__.return_value.read.return_value = json.dumps(payload).encode()
        with mock.patch.object(detector, "ALIGN_TV_API_URL", "https://bridge.invalid"), \
             mock.patch.object(detector, "ALIGN_TV_READ_TOKEN", "test-token"), \
             mock.patch.object(detector.urllib.request, "urlopen", return_value=response):
            return detector._fetch_plan("BTCUSD")

    def wait_payload(self, watch, **kw):
        payload = bridge_payload(confirmed=False, triggered=False, **kw)
        robot = payload["snapshots"]["M15"]["robotV12"]
        for key in ("entry", "sl", "tp1", "tp2", "entryZoneLow", "entryZoneHigh", "entryDecision"):
            robot[key] = None
        robot.update({"signal": "WAIT", "confirmed": False, "entryTriggered": False, "zoneWatch": watch})
        payload["snapshots"]["M15"]["confirmed"] = False
        return payload

    def test_lit_la_zone_de_veille_sans_en_faire_un_plan(self):
        plan = self.fetch(self.wait_payload(self.watch()))
        self.assertTrue(plan.watch_zone_now)
        self.assertEqual((plan.watch_zone_low, plan.watch_zone_high, plan.watch_direction), (99.0, 101.0, "LONG"))
        self.assertFalse(plan.fresh)
        self.assertFalse(plan.has_levels)
        self.assertFalse(plan.confirmed)
        self.assertFalse(plan.entry_triggered)
        self.assertIsNone(plan.entry)
        self.assertIsNone(plan.sl)
        self.assertIsNone(plan.tp1)

    def test_fail_closed_si_la_zone_est_invalide_ou_confirmee_ou_perimee(self):
        cas = {
            "bornes inversees": self.wait_payload(self.watch(entryZoneLow=101.0, entryZoneHigh=99.0)),
            "sens inconnu": self.wait_payload(self.watch(direction="WAIT")),
            "annonce confirmee": self.wait_payload(self.watch(confirmed=True)),
            "autre unite de plan": self.wait_payload(self.watch(planTimeframe="H1")),
            "snapshot perime": self.wait_payload(self.watch(), fresh=False),
        }
        for nom, payload in cas.items():
            with self.subTest(nom):
                plan = self.fetch(payload)
                self.assertFalse(plan.watch_zone_now, nom)

    def test_age_trop_grand_ferme_la_zone(self):
        plan = self.fetch(self.wait_payload(self.watch()))
        self.assertTrue(plan.watch_zone_now)
        plan.fetched_at -= detector.PLAN_FRESH_MAX_AGE_S + 5
        self.assertFalse(plan.watch_zone_now)

    def test_la_zone_de_veille_ne_change_pas_la_signature_des_evenements(self):
        a = self.fetch(self.wait_payload(self.watch()))
        b = self.fetch(self.wait_payload(None))
        self.assertTrue(a.watch_zone_now)
        self.assertFalse(b.watch_zone_now)
        # Même plan canonique des deux côtés : la zone de veille ne doit jamais créer un doublon d'événement.
        self.assertEqual((a.entry, a.sl, a.tp1, a.direction, a.confirmed, a.candidate_only),
                         (b.entry, b.sl, b.tp1, b.direction, b.confirmed, b.candidate_only))


class MessageZoneWatchTests(unittest.TestCase):
    CANAUX = {"BTC": "-100123", "GOLD": "-100456"}

    @staticmethod
    def plan(**extra):
        base = dict(
            direction=None, candidate_only=False, candidate_score=None, fresh_now=False,
            bridge_snapshot_fresh=True, strategy_valid=True, geometry_valid=False, has_levels=False,
            confirmed=False, strategy="SCALPING", entry_timeframe="M1",
            entry=None, entry_low=None, entry_high=None, sl=None, tp1=None, tp2=None,
            watch_zone_now=True, watch_zone_low=47435.2, watch_zone_high=47780.0, watch_direction="LONG",
        )
        base.update(extra)
        return SimpleNamespace(**base)

    def agitation(self, plan, market="BTC", impulse="HAUSSIER"):
        return ab._evenement_fast_vers_telegram({}, {
            "market": market, "state": "MARKET_ACTIVE", "price": 47896.0, "feed_source": "TradingView",
            "activity_window_s": 60, "activity_range_pct": 0.2, "net_change_pct": 0.15,
            "impulse_direction": impulse, "plan": plan,
        })

    def veille(self, plan, state=None):
        return ab._evenement_fast_vers_telegram(state if state is not None else {}, {
            "market": "BTC", "state": "INDICATOR_WATCH", "price": 47896.0, "feed_source": "TradingView M3",
            "indicator_direction": "HAUSSIER", "m1_direction": 1, "m3_direction": 1, "m5_direction": 0,
            "m15_direction": 1, "rsi_1m": 54.0, "rsi_3m": 53.0, "rsi_5m": 52.0, "rsi_15m": 51.0,
            "rsi_state": "NORMAL", "volume_state": "OK", "plan": plan,
        })

    def diffuse(self, evts, english=()):
        etat = {"canaux_marche": dict(self.CANAUX), "canal": ""}
        envois = []

        def faux_http(url, data=None, *args, **kwargs):
            envois.append(dict(__import__("urllib.parse", fromlist=["parse_qsl"]).parse_qsl(data.decode())))
            return {"ok": True, "result": {"message_id": len(envois)}}

        with mock.patch.object(ab, "http_json", side_effect=faux_http), \
             mock.patch.object(ab, "TELEGRAM_PULL_MODE", True), \
             mock.patch.object(ab, "DERNIER_ETAT", etat), \
             mock.patch.object(ab, "TOKEN", "test-token"), \
             mock.patch.object(ab, "TELEGRAM_HTML", True), \
             mock.patch.object(ab, "LANG_EN", set(english)), \
             mock.patch.object(ab, "boutons_chaine_marche", return_value='{"inline_keyboard": []}'):
            ab.diffuser_evenements(etat, set(), evts)
        return envois

    def test_la_ligne_zone_est_visible_sur_la_chaine_sans_aucun_niveau(self):
        envois = self.diffuse([self.agitation(self.plan())])
        self.assertEqual([e["chat_id"] for e in envois], ["-100123"])
        texte = envois[0]["text"]
        visible = texte.split("<blockquote", 1)[0]
        self.assertIn("Zone à attendre", visible)
        self.assertIn("47435,20", visible)
        self.assertIn("47780", visible)
        self.assertIn("plan LONG non confirmé", visible)
        self.assertNotIn("Pas de plan confirmé", visible)
        for interdit in ("Entry", "SL", "TP", "ENTRY READY", "NIVEAUX INDICATIFS"):
            self.assertNotIn(interdit, texte)
        self.assertFalse(ab.contient_niveaux(texte))
        self.assertFalse(ab.est_entree(texte))

    def test_version_anglaise(self):
        envois = self.diffuse([self.agitation(self.plan())], english={"-100123"})
        visible = envois[0]["text"].split("<blockquote", 1)[0]
        self.assertIn("Zone to wait for", visible)
        self.assertIn("LONG plan unconfirmed", visible)
        self.assertNotIn("Zone à attendre", visible)

    def test_sans_zone_valide_le_message_ne_change_pas(self):
        for extra in ({"watch_zone_now": False}, {"watch_direction": None}, {"watch_zone_low": 47780.0, "watch_zone_high": 47435.2},
                      {"watch_zone_low": None}, {"watch_zone_low": float("nan")}):
            with self.subTest(extra):
                fr = "\n".join(self.agitation(self.plan(**extra))[1])
                self.assertIn("Pas de plan confirmé • aucun niveau d'entrée", fr)
                self.assertNotIn("Zone à attendre", fr)
        fr = "\n".join(self.agitation(None)[1])
        self.assertIn("Pas de plan confirmé • aucun niveau d'entrée", fr)

    def test_texte_identique_d_un_tick_a_l_autre(self):
        a = self.agitation(self.plan())
        b = ab._evenement_fast_vers_telegram({}, {
            "market": "BTC", "state": "MARKET_ACTIVE", "price": 47896.0, "feed_source": "TradingView",
            "activity_window_s": 60, "activity_range_pct": 0.2, "net_change_pct": 0.15,
            "impulse_direction": "HAUSSIER", "plan": self.plan(),
        })
        self.assertEqual(a[1], b[1])
        self.assertEqual(a[2], b[2])

    def test_un_plan_candidat_avec_niveaux_garde_ses_niveaux_et_pas_de_ligne_zone_seule(self):
        candidat = self.plan(direction="LONG", candidate_only=True, candidate_score=65, fresh_now=True,
                             geometry_valid=True, has_levels=True, entry=47674.0, entry_low=47435.2,
                             entry_high=47780.0, sl=47392.0, tp1=48129.0, tp2=48206.0)
        fr = "\n".join(self.agitation(candidat)[1])
        self.assertIn("NIVEAUX INDICATIFS", fr)
        self.assertNotIn("Zone à attendre :", fr)

    def test_btc_et_gold_restent_separes(self):
        gold = self.plan(watch_zone_low=4001.0, watch_zone_high=4012.0, watch_direction="SHORT")
        envois = self.diffuse([self.agitation(gold, market="GOLD", impulse="BAISSIER")])
        self.assertEqual([e["chat_id"] for e in envois], ["-100456"])
        texte = envois[0]["text"]
        self.assertIn("4001 → 4012", texte)
        self.assertIn("plan SHORT non confirmé", texte)
        self.assertNotIn("47435", texte)
        self.assertNotIn("NASDAQ", texte.upper())

    def test_la_prealerte_affiche_la_zone_en_troisieme_ligne_et_dans_savoir_plus(self):
        state = {}
        item = self.veille(self.plan(), state)
        fr = item[1]
        self.assertTrue(fr[2].startswith("📍 Zone à attendre :"), fr)
        self.assertIn("plan LONG non confirmé", fr[2])
        self.assertEqual(sum("Zone à attendre :" in ligne for ligne in fr), 1)
        self.assertIn("Zone à attendre :", state["fast_detail"]["BTC"])
        self.assertIn("Zone to wait for:", state["fast_detail_en"]["BTC"])
        for interdit in ("Entry", "SL ", "TP"):
            self.assertNotIn(interdit, fr[2])
        # Sans zone : la préalerte reste exactement celle d'avant.
        sans = self.veille(self.plan(watch_zone_now=False))[1]
        self.assertFalse(any("Zone à attendre :" in ligne for ligne in sans))


if __name__ == "__main__":
    unittest.main()
