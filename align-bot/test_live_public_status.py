"""ALIGN LIVE public state is derived only from the canonical TABLEAU event stream."""
import unittest
from unittest.mock import patch

import align_bot as ab
import align_tableau_source as src


class LivePublicStatusTests(unittest.TestCase):
    NOW = 1_800_000_000

    def _r(self):
        return {"market": "BTC", "m1": [{"t": self.NOW, "c": 49000.0}]}

    def _event(self, event, sens="LONG", age_ms=0, moteur=None):
        payload = {
            "source": "ALIGN_TABLEAU",
            "event": event,
            "tickerid": "BINANCE:BTCUSDT",
            "interval": "1",
            "moteur": moteur or src.version_attendue(),
            "bar_time": str((self.NOW * 1000) - age_ms),
            "sens": sens,
            "texte": event,
        }
        if event == "PLAN":
            payload.update({"entry": 49000.0, "sl": 48900.0, "tp1": 49200.0})
        evt, erreur = src.normaliser(payload, self.NOW * 1000)
        self.assertIsNone(erreur)
        evt["recu_ms"] = (self.NOW * 1000) - age_ms
        return evt

    def _build(self, events=None, etat=None, status="ouvert", lu=True, legacy=None):
        events = events or {}
        r = self._r()
        if legacy:
            r.update(legacy)
        chaine = {
            "lu": {"BTC": self.NOW if lu else self.NOW - 600, "GOLD": self.NOW if lu else self.NOW - 600},
            "valide": {"BTC": self.NOW if lu else self.NOW - 600, "GOLD": self.NOW if lu else self.NOW - 600},
            "recu": {}, "evt": {}, "livre": {}, "orphelin": {},
        }
        with patch.object(ab, "CHAINE", chaine), \
             patch.object(ab, "lire_tableau", side_effect=lambda m: events.get(m, [])), \
             patch.object(ab, "etat_marche_hb", return_value=(status, None)), \
             patch.object(ab, "cme_ouvert", return_value=True):
            return ab.construire_live(etat or {}, {"BTC": r}, now=self.NOW)

    def test_legacy_mtf_snapshots_never_create_a_public_bias(self):
        legacy = {
            "require_tv_bridge": True,
            "tv_indicator_mtf": {"available": True, "snapshots": {"M15": {"direction": 1}}},
            "dirPlan": 1, "strat": "SWING", "bull": 10, "bear": 0, "dirs": [1] * 11,
        }
        market = self._build(legacy=legacy)["marches"][0]
        self.assertEqual((market["etat"], market["biais"], market["profil"]), ("calme", "indecis", "aucun"))
        self.assertEqual(market["source"], "ALIGN_TABLEAU")

    def test_fresh_tableau_preparation_publishes_only_its_direction(self):
        event = self._event("PREPARATION", sens="SHORT")
        market = self._build({"BTC": [event]})["marches"][0]
        self.assertEqual((market["etat"], market["biais"], market["profil"]), ("preparation", "baissier", "TABLEAU"))

    def test_announced_tableau_position_is_the_only_public_entry(self):
        event = self._event("PLAN", sens="LONG")
        etat = {"agenda_positions": {"BTC": {"pos": {
            "sens": "LONG", "entry": 49000.0, "maj": self.NOW, "annoncee": True, "refusee": False,
        }}}}
        market = self._build({"BTC": [event]}, etat=etat)["marches"][0]
        self.assertEqual((market["etat"], market["biais"], market["profil"]), ("entree", "haussier", "TABLEAU"))

    def test_unannounced_or_refused_plan_never_becomes_a_public_entry(self):
        event = self._event("PLAN", sens="LONG")
        for announced, refused in ((False, False), (True, True)):
            etat = {"agenda_positions": {"BTC": {"pos": {
                "sens": "LONG", "entry": 49000.0, "maj": self.NOW,
                "annoncee": announced, "refusee": refused,
            }}}}
            market = self._build({"BTC": [event]}, etat=etat)["marches"][0]
            self.assertEqual((market["etat"], market["biais"], market["profil"]), ("calme", "indecis", "aucun"))

    def test_expired_tableau_plan_fails_closed(self):
        event = self._event("PLAN", sens="LONG", age_ms=src.MAX_AGE_PLAN_MS + 1)
        market = self._build({"BTC": [event]})["marches"][0]
        self.assertEqual((market["etat"], market["biais"], market["profil"]), ("calme", "indecis", "aucun"))

    def test_stale_bridge_read_reports_perime_instead_of_fabricating_calm(self):
        market = self._build({}, lu=False)["marches"][0]
        self.assertEqual((market["etat"], market["biais"]), ("perime", "indecis"))

    def test_stale_price_feed_still_reports_perime(self):
        event = self._event("PREPARATION", sens="SHORT")
        market = self._build({"BTC": [event]}, status="perime")["marches"][0]
        self.assertEqual((market["etat"], market["biais"]), ("perime", "indecis"))

    def test_closed_market_remains_closed_without_fabricating_a_bias(self):
        market = self._build({}, status="ferme")["marches"][0]
        self.assertEqual((market["etat"], market["biais"], market["profil"]), ("ferme", "indecis", "aucun"))


if __name__ == "__main__":
    unittest.main()
