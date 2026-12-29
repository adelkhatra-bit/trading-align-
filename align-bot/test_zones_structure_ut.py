"""Zones structurelles 1h / 4h (FVG, order block, résistance, support) : du Pine v25 jusqu'au message Telegram.

Ce que l'utilisateur voit sur son indicateur (boîte FVG 4h, bandes order block, résistance / support) doit se lire aussi sur
Telegram. Le v25 exporte, pour 1h et 4h, la zone la plus proche au-dessus du prix, la plus proche en dessous et celle que la
bougie touche. Information seule : jamais Entry / SL / TP, jamais un déclencheur. Les seuils de confirmation ne bougent pas.
Chemin testé : Pine (contrat du texte) -> pont (validation fail-closed) -> détecteur (lecture) -> message (veille + Savoir plus).
"""
from __future__ import annotations

import json
import re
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
from align_tv_bridge import BridgeStore, _zones_struct
from test_align_fast_detector import bridge_payload
from test_align_tv_bridge import BASE_MS, INGEST, valid_payload

PINE = Path(__file__).resolve().parent / "archive" / "pine" / "ALIGN_MTF_PRO_v25.pine"
PINE_BTC = Path(__file__).resolve().parent / "archive" / "pine" / "ALIGN_BTC_MTF_PRO_v25.pine"

ZONES = {
    "H1": {"up": [3720.0, 3731.5, 1], "dn": [3640.0, 3650.0, 4], "in": None},
    "H4": {"up": [3760.0, 3790.0, 3], "dn": [3600.0, 3630.0, 1], "in": [3700.2, 3740.8, 2]},
}


def _wait_payload(**extra):
    payload = valid_payload(timeframe="M15")
    payload.update({"signal": "WAIT", "verdict": "AUCUNE ENTRÉE : configuration insuffisante", "confirmed": False,
                    "long_score": 20, "short_score": 10})
    payload.update(extra)
    return payload


class PineContractTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.source = PINE.read_text(encoding="utf-8")
        cls.helper = cls.source.split("f_align_v25_zq() =>", 1)[1].split("f_align_v25_zq_json(", 1)[0]

    def test_meme_calcul_que_l_indicateur_affiche(self):
        # FVG haussier / baissier, order block = dernière bougie opposée, résistance / support = pivots 5-5, 120 zones gardées.
        for attendu in ("if low > high[2]", "if high < low[2]", "if close[2] < open[2]", "if close[2] > open[2]",
                        "ta.pivothigh(high, 5, 5)", "ta.pivotlow(low, 5, 5)", "array.size(zqHi) > 120"):
            self.assertIn(attendu, self.helper)
        for kind in ("array.push(zqKd, 1)", "array.push(zqKd, 2)", "array.push(zqKd, 3)", "array.push(zqKd, 4)"):
            self.assertIn(kind, self.helper)

    def test_demande_1h_et_4h_sans_regarder_le_futur(self):
        for tf in ("60", "240"):
            self.assertRegex(self.source, r'request\.security\(syminfo\.tickerid, "%s", f_align_v25_zq\(\), lookahead = barmerge\.lookahead_off\)' % tf)

    def test_budget_request_security_respecte(self):
        # Appels exécutés : 12 (état) + 4 (niveaux) + 4 (fibo) + plan + 2 lower-tf/fallback + 1 heure M15 + 2 déclencheur = 26 ;
        # +2 pour les zones = 28 < 40 (limite TradingView).
        code = [l for l in self.source.splitlines() if "request.security" in l and not l.lstrip().startswith("//")]
        self.assertEqual(len(code), 13 - 2 + 0)  # 11 lignes d'origine + 2 zones = 13 lignes de code, 2 commentaires exclus
        self.assertEqual(sum("f_align_v25_zq()" in l for l in code), 2)

    def test_export_dans_le_payload(self):
        export = self.source.split("bridgePayload = ", 1)[1]
        self.assertIn('"zonesStruct":{"H1":\' + f_align_v25_zq_set_json(zqUpH1', export)
        self.assertIn('"H4":\' + f_align_v25_zq_set_json(zqUpH4', export)
        self.assertIn('"zonesUt":', export)  # le Fibo de l'incrément précédent est conservé

    def test_un_seul_zonesStruct_et_noms_sans_collision(self):
        self.assertEqual(self.source.count('"zonesStruct"'), 1)
        # Hors bloc visuel : déclaration + payload du bridge (2 occurrences chacune).
        # Dans le bloc visuel "VISUEL SEUL" : un seul appel de dessin par zone (lecture seule).
        marqueur = "VISUEL SEUL"
        self.assertIn(marqueur, self.source)
        avant, apres = self.source.split(marqueur, 1)
        for nom in ("zqUpH1", "zqDnL4", "zqInK1"):
            motif = r"(?<![A-Za-z0-9_])%s(?![A-Za-z0-9_])" % nom
            self.assertEqual(len(re.findall(motif, avant)), 2)
            self.assertEqual(len(re.findall(motif, apres)), 1)

    def test_aucune_decision_ni_niveau_ne_depend_des_zones(self):
        for protege in ("bridgeConfirmed = ", "bridgeSignal = ", "planConfirmedUi = ", "decisionS = "):
            ligne = next(l for l in self.source.splitlines() if l.startswith(protege))
            for interdit in ("zq", "zonesStruct"):
                self.assertNotIn(interdit, ligne)
        # Entry / SL / TP / score du payload restent calculés sans aucune zone structurelle.
        for ligne in self.source.splitlines():
            if ligne.startswith(("float ent", "float sl ", "float tp1", "float tp2", "float rr")):
                self.assertNotIn("zq", ligne)

    def test_json_borne_et_type_valide(self):
        bloc = self.source.split("f_align_v25_zq_json(float h, float l, int k) =>", 1)[1].split("\n\n", 1)[0]
        self.assertIn("bool ok = not na(h) and not na(l) and h > l and k >= 1 and k <= 4", bloc)
        self.assertIn('"null"', bloc)

    def test_variante_btc_dediee_non_modifiee(self):
        self.assertNotIn("zonesStruct", PINE_BTC.read_text(encoding="utf-8"))


class BridgeZonesStructTests(unittest.TestCase):
    def setUp(self):
        self.store = BridgeStore(INGEST, "b" * 64)

    def robot(self, payload):
        status, result = self.store.ingest(payload, INGEST, BASE_MS)
        self.assertEqual(status, 200, result)
        return self.store.read("BTCUSD", BASE_MS)[1]["snapshots"]["M15"]["robotV12"]

    def test_zones_valides_relayees_telles_quelles(self):
        robot = self.robot(_wait_payload(zonesStruct=ZONES))
        self.assertEqual(robot["zonesStruct"]["H1"], {"up": [3720.0, 3731.5, 1], "dn": [3640.0, 3650.0, 4]})
        self.assertEqual(robot["zonesStruct"]["H4"]["in"], [3700.2, 3740.8, 2])
        self.assertEqual(robot["signal"], "WAIT")
        self.assertIsNone(robot["entry"])  # jamais un niveau d'entrée

    def test_sans_zones_aucune_cle_vide_genante(self):
        self.assertEqual(self.robot(_wait_payload())["zonesStruct"], {})

    def test_les_zones_sont_relayees_aussi_pour_un_plan_confirme(self):
        robot = self.robot({**valid_payload(timeframe="M15"), "zonesStruct": ZONES})
        self.assertEqual(robot["zonesStruct"]["H4"]["up"], [3760.0, 3790.0, 3])
        self.assertIsNotNone(robot["entry"])  # le plan canonique n'est pas modifié

    def test_fonction_directe_fail_closed(self):
        self.assertEqual(_zones_struct(None), {})
        self.assertEqual(_zones_struct("H1"), {})
        self.assertEqual(_zones_struct({"H1": "x", "M15": {"up": [1.0, 2.0, 1]}, "D1": {"up": [1.0, 2.0, 1]}}), {})
        mauvaises = {
            "bornes inversees": [3731.5, 3720.0, 1],
            "bornes egales": [3720.0, 3720.0, 1],
            "negative": [-3.0, 5.0, 1],
            "type inconnu": [3720.0, 3731.5, 9],
            "type zero": [3720.0, 3731.5, 0],
            "type fractionnaire": [3720.0, 3731.5, 1.5],
            "zone demesuree": [100.0, 400.0, 1],
            "NaN": [float("nan"), 3731.5, 1],
            "infini": [3720.0, float("inf"), 1],
            "texte": ["a", "b", 1],
            "trop court": [3720.0, 3731.5],
            "trop long": [3720.0, 3731.5, 1, 7],
            "pas une liste": "3720",
        }
        for nom, valeur in mauvaises.items():
            with self.subTest(nom):
                self.assertEqual(_zones_struct({"H1": {"in": valeur}}), {}, nom)

    def test_une_zone_valide_survit_a_une_zone_invalide(self):
        brut = {"H1": {"up": [1.0, 0.5, 1], "dn": [3640.0, 3650.0, 4]}, "H4": {"in": [9.0, 1.0, 2]}}
        self.assertEqual(_zones_struct(brut), {"H1": {"dn": [3640.0, 3650.0, 4]}})

    def test_up_sous_dn_est_incoherent_et_ecarte(self):
        brut = {"H1": {"up": [3640.0, 3650.0, 1], "dn": [3720.0, 3731.5, 4], "in": [3690.0, 3700.0, 2]}}
        self.assertEqual(_zones_struct(brut), {"H1": {"in": [3690.0, 3700.0, 2]}})

    def test_aucune_ut_hors_1h_4h(self):
        self.assertEqual(_zones_struct({"M15": {"in": [1.0, 1.2, 1]}, "D": {"in": [1.0, 1.2, 1]}}), {})

    def test_les_zones_ne_creent_pas_de_plan_ni_de_signal(self):
        robot = self.robot(_wait_payload(zonesStruct=ZONES))
        self.assertIsNone(robot.get("candidatePlan"))
        self.assertIs(robot["entryTriggered"], False)


class DetectorZonesStructTests(unittest.TestCase):
    def fetch(self, payload):
        response = mock.MagicMock()
        response.__enter__.return_value.read.return_value = json.dumps(payload).encode()
        with mock.patch.object(detector, "ALIGN_TV_API_URL", "https://bridge.invalid"), \
             mock.patch.object(detector, "ALIGN_TV_READ_TOKEN", "test-token"), \
             mock.patch.object(detector.urllib.request, "urlopen", return_value=response):
            return detector._fetch_plan("BTCUSD")

    def payload(self, zones, **kw):
        payload = bridge_payload(**kw)
        payload["snapshots"]["M15"]["robotV12"]["zonesStruct"] = zones
        return payload

    def test_defaut_vide(self):
        self.assertEqual(detector.Plan(symbol="BTCUSD", fresh=False).zones_struct, ())
        self.assertEqual(self.fetch(bridge_payload()).zones_struct, ())

    def test_lit_les_zones_dans_l_ordre_ut_cote(self):
        plan = self.fetch(self.payload(ZONES))
        self.assertEqual(plan.zones_struct, (
            ("H1", "up", 3720.0, 3731.5, 1), ("H1", "dn", 3640.0, 3650.0, 4),
            ("H4", "up", 3760.0, 3790.0, 3), ("H4", "dn", 3600.0, 3630.0, 1), ("H4", "in", 3700.2, 3740.8, 2)))

    def test_valeurs_invalides_ignorees(self):
        plan = self.fetch(self.payload({"H1": {"up": [5.0, 4.0, 1], "dn": [3640.0, 3650.0, 7], "in": "x"},
                                        "H4": {"in": [3700.2, 3740.8, 2]}, "D1": {"in": [1.0, 2.0, 1]}}))
        self.assertEqual(plan.zones_struct, (("H4", "in", 3700.2, 3740.8, 2),))
        self.assertEqual(self.fetch(self.payload("H1")).zones_struct, ())

    def test_snapshot_perime_ferme_les_zones(self):
        self.assertEqual(self.fetch(self.payload(ZONES, fresh=False)).zones_struct, ())

    def test_ne_change_ni_le_plan_ni_la_signature_anti_doublon(self):
        a, b = self.fetch(self.payload(ZONES)), self.fetch(bridge_payload())
        for champ in ("entry", "sl", "tp1", "tp2", "confirmed", "direction", "fresh", "has_levels"):
            self.assertEqual(getattr(a, champ), getattr(b, champ), champ)
        state = detector.MarketState(symbol="BTCUSD", label="BTC")
        state.plan = a
        cle_a = state._alert_key("PREALERTE")
        state.plan = b
        self.assertEqual(cle_a, state._alert_key("PREALERTE"))


class MessageZonesStructTests(unittest.TestCase):
    @staticmethod
    def plan(**extra):
        base = dict(watch_zone_now=True, watch_zone_low=3695.95, watch_zone_high=3737.96, watch_direction="SHORT",
                    watch_zones_ut=(), zones_struct=())
        base.update(extra)
        return SimpleNamespace(**base)

    ZS = (("H1", "up", 3720.0, 3731.5, 1), ("H1", "dn", 3640.0, 3650.0, 4),
          ("H4", "up", 3760.0, 3790.0, 3), ("H4", "dn", 3600.0, 3630.0, 1), ("H4", "in", 3700.2, 3740.8, 2))

    def test_veille_short_prend_la_zone_au_dessus_ou_celle_touchee(self):
        fr = ab.ligne_zone_m15_veille(self.plan(zones_struct=self.ZS))
        self.assertEqual(fr, "📍 Zone à attendre : 3695,95 → 3737,96 • plan SHORT non confirmé • ℹ️ repère 1h FVG (pas l'entrée) : 3720 → 3731,50 • ℹ️ repère 4h OB (pas l'entrée) : 3700,20 → 3740,80")

    def test_veille_long_prend_la_zone_en_dessous_ou_celle_touchee(self):
        fr = ab.ligne_zone_m15_veille(self.plan(watch_direction="LONG", zones_struct=self.ZS))
        self.assertEqual(fr, "📍 Zone à attendre : 3695,95 → 3737,96 • plan LONG non confirmé • ℹ️ repère 1h Sup. (pas l'entrée) : 3640 → 3650 • ℹ️ repère 4h OB (pas l'entrée) : 3700,20 → 3740,80")

    def test_veille_anglais_memes_chiffres(self):
        en = ab.ligne_zone_m15_veille(self.plan(zones_struct=self.ZS), True)
        self.assertEqual(en, "📍 Zone to wait for: 3695,95 → 3737,96 • SHORT plan unconfirmed • ℹ️ reference 1h FVG (not the entry) : 3720 → 3731,50 • ℹ️ reference 4h OB (not the entry) : 3700,20 → 3740,80")

    def test_une_seule_ligne_sans_niveau_d_entree(self):
        for anglais in (False, True):
            ligne = ab.ligne_zone_m15_veille(self.plan(zones_struct=self.ZS), anglais)
            self.assertNotIn("\n", ligne)
            for interdit in ("Entry", "ENTRÉE", "SL", "TP", "R:R"):
                self.assertNotIn(interdit, ligne)

    def test_structure_prioritaire_et_fibo_en_repli_par_ut(self):
        plan = self.plan(zones_struct=(("H4", "in", 3700.2, 3740.8, 2),), watch_zones_ut=(("H1", 3702.5, 3730.0), ("H4", 3690.0, 3750.0)))
        self.assertEqual(ab.ligne_zone_m15_veille(plan),
                         "📍 Zone à attendre : 3695,95 → 3737,96 • plan SHORT non confirmé • ℹ️ repère 1h (pas l'entrée) : 3702,50 → 3730 • ℹ️ repère 4h OB (pas l'entrée) : 3700,20 → 3740,80")

    def test_sans_zones_la_ligne_est_inchangee(self):
        self.assertEqual(ab.ligne_zone_m15_veille(self.plan()), "📍 Zone à attendre : 3695,95 → 3737,96 • plan SHORT non confirmé")
        self.assertEqual(ab.ligne_zone_m15_veille(SimpleNamespace(watch_zone_now=True, watch_zone_low=1.0, watch_zone_high=2.0,
                                                                  watch_direction="LONG")), "📍 Zone à attendre : 1 → 2 • plan LONG non confirmé")

    def test_texte_stable_d_un_tick_a_l_autre(self):
        plan = self.plan(zones_struct=self.ZS)
        self.assertEqual(ab.ligne_zone_m15_veille(plan), ab.ligne_zone_m15_veille(plan))

    def test_zones_invalides_ignorees_sans_exception(self):
        plan = self.plan(zones_struct=(("H1", "up", 3731.5, 3720.0, 1), ("H4", "in", float("nan"), 2.0, 1), ("D1", "in", 1.0, 2.0, 1),
                                       ("H1", "xx", 1.0, 2.0, 1), ("H1", "in", 1.0, 2.0, 9), "x", None, ("H1",), ("H1", "in", "a", "b", 1)))
        self.assertEqual(ab.ligne_zone_m15_veille(plan), "📍 Zone à attendre : 3695,95 → 3737,96 • plan SHORT non confirmé")

    def test_pas_de_zone_m15_pas_de_ligne(self):
        self.assertIsNone(ab.ligne_zone_m15_veille(self.plan(watch_zone_now=False, zones_struct=self.ZS)))

    def test_savoir_plus_liste_les_zones_de_haut_en_bas(self):
        lignes = ab.lignes_zones_grandes_ut({"zones_struct": self.ZS})
        self.assertEqual(lignes, [
            "🧱 Zones des grandes UT (celles de ton indicateur, info seule — pas une entrée)",
            "• 4h : au-dessus Résistance 3760 → 3790 • touchée Order Block 3700,20 → 3740,80 • en dessous FVG 3600 → 3630",
            "• 1h : au-dessus FVG 3720 → 3731,50 • en dessous Support 3640 → 3650"])
        en = ab.lignes_zones_grandes_ut({"zones_struct": self.ZS}, True)
        self.assertEqual(en[0], "🧱 Big-timeframe zones (same as your indicator, info only — not an entry)")
        self.assertEqual(en[1], "• 4h : above Resistance 3760 → 3790 • touched Order Block 3700,20 → 3740,80 • below FVG 3600 → 3630")

    def test_savoir_plus_vide_sans_zone_ou_zone_invalide(self):
        self.assertEqual(ab.lignes_zones_grandes_ut({}), [])
        self.assertEqual(ab.lignes_zones_grandes_ut(None), [])
        self.assertEqual(ab.lignes_zones_grandes_ut({"zones_struct": (("H1", "in", 5.0, 4.0, 1), "x")}), [])
        self.assertEqual(ab.lignes_zones_grandes_ut(SimpleNamespace(zones_struct=None)), [])

    def test_bloc_strategie_ajoute_les_zones_a_la_fin_sans_toucher_aux_etapes(self):
        plan = dict(available=True, direction=-1, zone_low=3695.95, zone_high=3737.96, price=3750.0, strategy="SWING",
                    entry_timeframe="H1", confirmed=False, decision=None)
        sans = ab.lignes_strategie_entree(plan, -1)
        avec = ab.lignes_strategie_entree({**plan, "zones_struct": self.ZS}, -1)
        self.assertEqual(avec[:len(sans)], sans)
        self.assertEqual(avec[len(sans):], ab.lignes_zones_grandes_ut({"zones_struct": self.ZS}))
        avec_en = ab.lignes_strategie_entree({**plan, "zones_struct": self.ZS}, -1, True)
        self.assertEqual(avec_en[:len(sans)], ab.lignes_strategie_entree(plan, -1, True))
        # Plan indisponible : version générique inchangée, aucune zone inventée.
        self.assertEqual(ab.lignes_strategie_entree({"available": False, "zones_struct": self.ZS}),
                         ab.lignes_strategie_entree(None))

    def test_relais_depuis_le_plan_du_detecteur(self):
        plan = detector.Plan(symbol="BTCUSD", fresh=True, geometry_valid=True, strategy_valid=True, direction="SHORT",
                             entry=3750.0, sl=3780.0, tp1=3700.0, tp2=3650.0, entry_low=3745.0, entry_high=3755.0,
                             strategy="SWING", entry_timeframe="H1", zones_struct=self.ZS)
        d = ab._plan_dict_detecteur(plan, 3752.0)
        self.assertEqual(d["zones_struct"], self.ZS)
        self.assertEqual(d["direction"], -1)  # le plan lui-même n'est pas touché

    def test_zones_depuis_robot_fail_closed(self):
        self.assertEqual(ab.zones_struct_depuis_robot(None), ())
        self.assertEqual(ab.zones_struct_depuis_robot({"H1": {"up": [1.0, 2.0, 1], "dn": "x", "in": [2.0, 1.0, 1]}, "H4": 3}),
                         (("H1", "up", 1.0, 2.0, 1),))


class LigneBlancheTests(unittest.TestCase):
    """La ligne blanche de l'indicateur (entryDecision : clôture au-delà = déclencheur) arrive jusqu'à Telegram."""

    def test_pont_la_relaie_dans_la_veille_et_jamais_hors_zone(self):
        store = BridgeStore(INGEST, "b" * 64)
        status, _ = store.ingest(_wait_payload(), INGEST, BASE_MS)
        self.assertEqual(status, 200)
        watch = store.read("BTCUSD", BASE_MS)[1]["snapshots"]["M15"]["robotV12"]["zoneWatch"]
        self.assertEqual(watch["entryDecision"], 100.0)
        self.assertTrue(watch["entryZoneLow"] < watch["entryDecision"] < watch["entryZoneHigh"])
        for interdit in ("entry", "sl", "tp1", "tp2"):
            self.assertNotIn(interdit, watch)

    def test_detecteur_lit_la_ligne_blanche_de_la_veille_et_du_plan(self):
        d = DetectorZonesStructTests()
        plan = d.fetch(d.payload(ZONES))
        self.assertIsNotNone(plan.decision)
        self.assertTrue(plan.entry_low < plan.decision < plan.entry_high)
        self.assertEqual(detector.Plan(symbol="BTCUSD", fresh=False).decision, None)
        self.assertEqual(detector.Plan(symbol="BTCUSD", fresh=False).watch_decision, None)

    def test_detecteur_ignore_une_ligne_blanche_hors_zone(self):
        d = DetectorZonesStructTests()
        payload = d.payload(ZONES)
        robot = payload["snapshots"]["M15"]["robotV12"]
        robot["entryDecision"] = robot["entryZoneHigh"] + 5
        self.assertIsNone(d.fetch(payload).decision)

    def test_ligne_de_veille_avec_ligne_blanche_fr_en(self):
        plan = SimpleNamespace(watch_zone_now=True, watch_zone_low=3695.95, watch_zone_high=3737.96, watch_direction="SHORT",
                               watch_zones_ut=(), zones_struct=(), watch_decision=3716.96)
        self.assertEqual(ab.ligne_zone_m15_veille(plan),
                         "📍 Zone à attendre : 3695,95 → 3737,96 • ⚪ ligne blanche : 3716,96 • plan SHORT non confirmé")
        self.assertEqual(ab.ligne_zone_m15_veille(plan, True),
                         "📍 Zone to wait for: 3695,95 → 3737,96 • ⚪ white line: 3716,96 • SHORT plan unconfirmed")

    def test_ligne_blanche_invalide_ou_hors_zone_ignoree(self):
        for valeur in (None, "x", float("nan"), 3600.0, 3800.0, 3695.95, 3737.96):
            with self.subTest(valeur):
                plan = SimpleNamespace(watch_zone_now=True, watch_zone_low=3695.95, watch_zone_high=3737.96,
                                       watch_direction="SHORT", watch_decision=valeur)
                self.assertEqual(ab.ligne_zone_m15_veille(plan), "📍 Zone à attendre : 3695,95 → 3737,96 • plan SHORT non confirmé")

    def test_comment_entrer_donne_le_niveau_de_la_ligne_blanche(self):
        plan = detector.Plan(symbol="BTCUSD", fresh=True, geometry_valid=True, strategy_valid=True, direction="SHORT",
                             entry=3727.98, sl=3752.71, tp1=3675.58, tp2=3650.0, entry_low=3695.95, entry_high=3737.96,
                             strategy="SWING", entry_timeframe="H1", decision=3716.96)
        d = ab._plan_dict_detecteur(plan, 3750.0)
        self.assertEqual(d["decision"], 3716.96)
        lignes = "\n".join(ab.lignes_strategie_entree(d, -1))
        self.assertIn("ferme sous 3716,96", lignes)
        # Sans niveau : formulation générique inchangée.
        d["decision"] = None
        self.assertIn("ferme dans le sens SHORT", "\n".join(ab.lignes_strategie_entree(d, -1)))


if __name__ == "__main__":
    unittest.main()
