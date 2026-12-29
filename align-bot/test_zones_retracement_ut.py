"""Zones de retracement 1h / 4h : du Pine v25 jusqu'à la ligne de veille Telegram.

Le v25 envoie, en plus de la zone M15 canonique, la zone de retracement 50 % -> 78,6 % du dernier mouvement 1h et 4h
(même calcul que la zone M15). Ce sont des informations seules : jamais Entry / SL / TP, jamais un déclencheur.
Chemin testé : Pine (contrat du texte) -> pont (validation fail-closed) -> détecteur (lecture) -> message (une seule ligne).
Aucun seuil de confirmation n'est modifié ; BTC et GOLD restent séparés ; la signature anti-doublon ne change pas.
"""
from __future__ import annotations

import json
import math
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
from align_tv_bridge import BridgeStore, _zones_ut_retracement
from test_align_fast_detector import bridge_payload
from test_align_tv_bridge import BASE_MS, INGEST, valid_payload

PINE = Path(__file__).resolve().parent / "archive" / "pine" / "ALIGN_MTF_PRO_v25.pine"
PINE_BTC = Path(__file__).resolve().parent / "archive" / "pine" / "ALIGN_BTC_MTF_PRO_v25.pine"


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


class PineContractTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.source = PINE.read_text(encoding="utf-8")

    def test_le_payload_exporte_les_zones_1h_et_4h_et_leur_sens(self):
        export = self.source.split("bridgePayload = ", 1)[1]
        self.assertIn('"zonesDir":', export)
        self.assertIn('"zonesUt":{"H1":\' + f_align_v25_zone_json(x1H, x1L, bridgeZonesDir)', export)
        self.assertIn('"H4":\' + f_align_v25_zone_json(x4H, x4L, bridgeZonesDir)', export)

    def test_les_zones_ne_sont_exportees_que_pour_un_plan_valide(self):
        self.assertIn("int bridgeZonesDir = bridgePlanValid ? dirFig : 0", self.source)
        helper = self.source.split("f_align_v25_zone_json(float h, float l, int d) =>", 1)[1].split("\n\n", 1)[0]
        self.assertIn("bool ok = d != 0 and not na(h) and not na(l) and r > 0", helper)
        self.assertIn('ok ? "[" + f_align_v25_json_num(lo) + "," + f_align_v25_json_num(hi) + "]" : "null"', helper)

    def test_meme_formule_que_la_zone_m15_canonique(self):
        # zone à attendre canonique : SHORT [50 %, 78,6 %] au-dessus du bas ; LONG [78,6 %, 50 %] sous le haut.
        self.assertIn("f50  = dirPlan == -1 ? fL + 0.5 * fR : fH - 0.5 * fR", self.source)
        self.assertIn("f786 = dirPlan == -1 ? fL + 0.786 * fR : fH - 0.786 * fR", self.source)
        helper = self.source.split("f_align_v25_zone_json(float h, float l, int d) =>", 1)[1].split("\n\n", 1)[0]
        self.assertIn("float lo = ok ? (d == -1 ? l + 0.5 * r : h - 0.786 * r) : na", helper)
        self.assertIn("float hi = ok ? (d == -1 ? l + 0.786 * r : h - 0.5 * r) : na", helper)

    def test_aucune_decision_ni_niveau_ne_depend_des_zones_par_ut(self):
        # Les zones par UT ne servent qu'à l'export : aucune des variables de décision ne les lit.
        for protege in ("bridgeConfirmed = ", "bridgeSignal = ", "planConfirmedUi = ", "decisionS = "):
            ligne = next(l for l in self.source.splitlines() if l.startswith(protege))
            self.assertNotIn("zone_json", ligne)
            self.assertNotIn("zonesUt", ligne)
            self.assertNotIn("bridgeZonesDir", ligne)

    def test_variante_btc_dediee_non_modifiee(self):
        self.assertNotIn("zonesUt", PINE_BTC.read_text(encoding="utf-8"))


class BridgeZonesUtTests(unittest.TestCase):
    def setUp(self):
        self.store = BridgeStore(INGEST, "b" * 64)

    def robot(self, payload):
        status, result = self.store.ingest(payload, INGEST, BASE_MS)
        self.assertEqual(status, 200, result)
        return self.store.read("BTCUSD", BASE_MS)[1]["snapshots"]["M15"]["robotV12"]

    def test_zones_valides_rattachees_a_la_veille_sans_aucun_niveau(self):
        robot = self.robot(_wait_payload(zonesDir="LONG", zonesUt={"H1": [99.2, 100.6], "H4": [98.0, 100.9]}))
        watch = robot["zoneWatch"]
        self.assertEqual(watch["zonesUt"], {"H1": [99.2, 100.6], "H4": [98.0, 100.9]})
        self.assertEqual(set(watch), {"direction", "entryZoneLow", "entryZoneHigh", "entryDecision", "planTimeframe", "confirmed", "zonesUt"})
        self.assertEqual(robot["signal"], "WAIT")
        self.assertIsNone(robot["entry"])
        self.assertIsNone(robot.get("candidatePlan"))

    def test_sans_zones_la_veille_reste_identique(self):
        watch = self.robot(_wait_payload())["zoneWatch"]
        self.assertNotIn("zonesUt", watch)
        self.assertEqual(set(watch), {"direction", "entryZoneLow", "entryZoneHigh", "entryDecision", "planTimeframe", "confirmed"})

    def test_sens_different_du_plan_ou_absent_ignore_les_zones(self):
        for nom, extra in {
            "sens oppose": {"zonesDir": "SHORT", "zonesUt": {"H1": [99.2, 100.6]}},
            "sens absent": {"zonesUt": {"H1": [99.2, 100.6]}},
            "sens nul": {"zonesDir": None, "zonesUt": {"H1": [99.2, 100.6]}},
            "sens inconnu": {"zonesDir": "NEUTRAL", "zonesUt": {"H1": [99.2, 100.6]}},
        }.items():
            with self.subTest(nom):
                self.assertNotIn("zonesUt", self.robot(_wait_payload(**extra))["zoneWatch"])

    def test_valeurs_invalides_ignorees_une_par_une(self):
        base = {"zonesDir": "LONG"}
        cas = {
            "bornes inversees": {"H1": [100.6, 99.2]},
            "bornes egales": {"H1": [100.0, 100.0]},
            "zero": {"H1": [0, 100.0]},
            "negatif": {"H1": [-1.0, 100.0]},
            "texte": {"H1": ["a", "b"]},
            "nul": {"H1": [None, 100.0]},
            "longueur": {"H1": [99.0, 100.0, 101.0]},
            "pas une liste": {"H1": "99-100"},
            "zone demesuree": {"H1": [10.0, 100.0]},
            "UT hors contrat": {"M15": [99.2, 100.6], "D1": [99.2, 100.6], "H2": [99.2, 100.6]},
            "pas un dictionnaire": [99.2, 100.6],
        }
        for nom, zones in cas.items():
            with self.subTest(nom):
                self.assertNotIn("zonesUt", self.robot(_wait_payload(**base, zonesUt=zones))["zoneWatch"], nom)

    def test_une_ut_valide_survit_a_une_ut_invalide(self):
        robot = self.robot(_wait_payload(zonesDir="LONG", zonesUt={"H1": [100.6, 99.2], "H4": [98.0, 100.9]}))
        self.assertEqual(robot["zoneWatch"]["zonesUt"], {"H4": [98.0, 100.9]})

    def test_pas_de_veille_pas_de_zones(self):
        for verdict in ("PLAN INVALIDÉ : aucune entrée sur ce plan", "TP1 ATTEINT : ne pas entrer sur ce plan",
                        "AUCUNE ENTRÉE : risque ou gain/risque insuffisant", "AUCUN PLAN FIGÉ"):
            with self.subTest(verdict=verdict):
                robot = self.robot(_wait_payload(verdict=verdict, zonesDir="LONG", zonesUt={"H1": [99.2, 100.6]}))
                self.assertIsNone(robot.get("zoneWatch"))

    def test_fonction_directe_fail_closed(self):
        self.assertEqual(_zones_ut_retracement("LONG", "LONG", {"H1": [99.0, 100.0]}), {"H1": [99.0, 100.0]})
        self.assertEqual(_zones_ut_retracement("LONG", "long", {"H4": [99.0, 100.0]}), {"H4": [99.0, 100.0]})
        self.assertEqual(_zones_ut_retracement(None, "LONG", {"H1": [99.0, 100.0]}), {})
        self.assertEqual(_zones_ut_retracement("SHORT", "LONG", {"H1": [99.0, 100.0]}), {})
        self.assertEqual(_zones_ut_retracement("LONG", "LONG", None), {})
        self.assertEqual(_zones_ut_retracement("LONG", "LONG", {"H1": [float("nan"), 100.0]}), {})
        self.assertEqual(_zones_ut_retracement("LONG", "LONG", {"H1": [99.0, float("inf")]}), {})


class DetectorZonesUtTests(unittest.TestCase):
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

    def test_lit_les_zones_1h_4h_de_la_veille(self):
        plan = self.fetch(self.wait_payload(self.watch(zonesUt={"H1": [99.2, 100.6], "H4": [98.0, 100.9]})))
        self.assertTrue(plan.watch_zone_now)
        self.assertEqual(plan.watch_zones_ut, (("H1", 99.2, 100.6), ("H4", 98.0, 100.9)))
        self.assertFalse(plan.has_levels)
        self.assertFalse(plan.confirmed)
        self.assertIsNone(plan.entry)

    def test_defaut_vide(self):
        self.assertEqual(self.fetch(self.wait_payload(self.watch())).watch_zones_ut, ())
        self.assertEqual(detector.Plan(symbol="BTCUSD", fresh=False).watch_zones_ut, ())

    def test_valeurs_invalides_ignorees(self):
        plan = self.fetch(self.wait_payload(self.watch(zonesUt={
            "H1": [100.0, 99.0], "H4": [98.0, 100.9], "M15": [99.0, 100.0], "D1": [1.0, 2.0],
        })))
        self.assertEqual(plan.watch_zones_ut, (("H4", 98.0, 100.9),))
        plan = self.fetch(self.wait_payload(self.watch(zonesUt="H1")))
        self.assertEqual(plan.watch_zones_ut, ())

    def test_zone_de_veille_invalide_ou_perimee_ferme_aussi_les_zones_par_ut(self):
        zones = {"H1": [99.2, 100.6]}
        for nom, payload in {
            "annonce confirmee": self.wait_payload(self.watch(confirmed=True, zonesUt=zones)),
            "bornes inversees": self.wait_payload(self.watch(entryZoneLow=101.0, entryZoneHigh=99.0, zonesUt=zones)),
            "snapshot perime": self.wait_payload(self.watch(zonesUt=zones), fresh=False),
        }.items():
            with self.subTest(nom):
                self.assertEqual(self.fetch(payload).watch_zones_ut, (), nom)

    def test_les_zones_ne_changent_pas_la_signature_anti_doublon(self):
        a = self.fetch(self.wait_payload(self.watch(zonesUt={"H1": [99.2, 100.6], "H4": [98.0, 100.9]})))
        b = self.fetch(self.wait_payload(self.watch()))
        state = detector.MarketState(symbol="BTCUSD", label="BTC")
        state.plan = a
        key_a = state._alert_key("PREALERTE")
        state.plan = b
        self.assertEqual(key_a, state._alert_key("PREALERTE"))


class MessageZonesUtTests(unittest.TestCase):
    @staticmethod
    def plan(**extra):
        base = dict(watch_zone_now=True, watch_zone_low=3695.95, watch_zone_high=3737.96, watch_direction="SHORT",
                    watch_zones_ut=())
        base.update(extra)
        return SimpleNamespace(**base)

    def test_ligne_inchangee_sans_zones(self):
        plan = self.plan()
        self.assertEqual(ab.ligne_zone_m15_veille(plan), "📍 Zone à attendre : 3695,95 → 3737,96 • plan SHORT non confirmé")
        self.assertEqual(ab.ligne_zone_m15_veille(plan, True), "📍 Zone to wait for: 3695,95 → 3737,96 • SHORT plan unconfirmed")
        self.assertEqual(ab.ligne_zone_m15_veille(SimpleNamespace(watch_zone_now=True, watch_zone_low=1.0,
                                                                  watch_zone_high=2.0, watch_direction="LONG")),
                         "📍 Zone à attendre : 1 → 2 • plan LONG non confirmé")

    def test_ligne_unique_avec_zones_1h_4h(self):
        plan = self.plan(watch_zones_ut=(("H1", 3702.5, 3730.0), ("H4", 3690.0, 3750.0)))
        fr = ab.ligne_zone_m15_veille(plan)
        en = ab.ligne_zone_m15_veille(plan, True)
        self.assertEqual(fr, "📍 Zone à attendre : 3695,95 → 3737,96 • plan SHORT non confirmé • ℹ️ repère 1h (pas l'entrée) : 3702,50 → 3730 • ℹ️ repère 4h (pas l'entrée) : 3690 → 3750")
        self.assertEqual(en, "📍 Zone to wait for: 3695,95 → 3737,96 • SHORT plan unconfirmed • ℹ️ reference 1h (not the entry) : 3702,50 → 3730 • ℹ️ reference 4h (not the entry) : 3690 → 3750")
        for ligne in (fr, en):
            self.assertNotIn("\n", ligne)
            for interdit in ("Entry", "ENTRÉE", "SL", "TP", "R:R"):
                self.assertNotIn(interdit, ligne)

    def test_texte_stable_d_un_tick_a_l_autre(self):
        plan = self.plan(watch_zones_ut=(("H1", 3702.5, 3730.0),))
        self.assertEqual(ab.ligne_zone_m15_veille(plan), ab.ligne_zone_m15_veille(plan))

    def test_zone_invalide_ignoree_sans_casser_la_ligne(self):
        plan = self.plan(watch_zones_ut=(("H1", 3730.0, 3702.5), ("H4", float("nan"), 3750.0), ("D1", 1.0, 2.0),
                                         ("H4", "a", "b"), "x", ("H1",), None))
        self.assertEqual(ab.ligne_zone_m15_veille(plan), "📍 Zone à attendre : 3695,95 → 3737,96 • plan SHORT non confirmé")

    def test_pas_de_zone_m15_pas_de_ligne_meme_avec_zones_par_ut(self):
        self.assertIsNone(ab.ligne_zone_m15_veille(self.plan(watch_zone_now=False, watch_zones_ut=(("H1", 1.0, 2.0),))))
        self.assertIsNone(ab.ligne_zone_m15_veille(None))


if __name__ == "__main__":
    unittest.main()
