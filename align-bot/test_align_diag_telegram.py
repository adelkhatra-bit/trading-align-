import json
import os
import time
import tempfile
import unittest
import urllib.parse
from pathlib import Path
from unittest.mock import patch

import align_bot as ab


OWNER_ID = 4815162342


def message_update(text="/diag", chat_id=OWNER_ID, from_id=OWNER_ID, chat_type="private", update_id=1):
    return {
        "update_id": update_id,
        "message": {
            "message_id": 10,
            "date": 1795431000,
            "chat": {"id": chat_id, "type": chat_type},
            "from": {"id": from_id, "first_name": "ALIGN"},
            "text": text,
        },
    }


class AlignTelegramDiagTests(unittest.TestCase):
    @staticmethod
    def bridge_ok(active="M15", fresh=True, age_ms=30_000):
        required = ("M5", "M15", "H1", "H4", "D1", "W1")
        return {
            "available": True,
            "reason": None,
            "activeTimeframe": active,
            "activeTimeframeAgeMs": age_ms,
            "canonicalPlanTimeframe": "M15",
            "canonicalPlanFresh": True,
            "snapshots": {tf: {"fresh": fresh, "ageMs": age_ms} for tf in required},
        }

    def diag_file(self, directory):
        return os.path.join(directory, "align_diag.json")

    def test_diag_reports_real_entry_sl_tp_rr_and_trigger_gate(self):
        bridge = self.bridge_ok("M15")
        bridge["snapshots"]["M15"].update({
            "price": 100.5,
            "confirmed": True,
            "robotFresh": True,
            "robotV12": {
                "planTimeframe": "M15", "strategy": "SCALPING", "entryTimeframe": "M1",
                "signal": "LONG", "verdict": "LONG", "confirmed": True, "entryTriggered": True,
                "entry": 100, "sl": 95, "tp1": 110, "tp2": 115,
                "entryZoneLow": 99, "entryZoneHigh": 101, "entryDecision": 100,
                "entryBarTime": 1795430000000, "entryBarOpen": 100,
                "entryBarHigh": 101, "entryBarLow": 99, "entryBarClose": 100.5,
            },
        })
        with tempfile.TemporaryDirectory() as runner_temp, \
             patch.dict(os.environ, {"RUNNER_TEMP": runner_temp}), \
             patch.object(ab, "fetch_tv_mtf", side_effect=[bridge, bridge]), \
             patch.object(ab, "cme_ouvert", return_value=True):
            rendered = ab.texte_diag(str(OWNER_ID))
        self.assertIn("PLAN M15 LONG", rendered)
        self.assertIn("Entrée 100", rendered)
        self.assertIn("SL 95", rendered)
        self.assertIn("TP1 110", rendered)
        self.assertIn("TP2 115", rendered)
        self.assertIn("R/R 1:2,00", rendered)
        self.assertIn("GARDES DU PLAN OK", rendered)

    def test_diag_reports_pine_candidate_as_watch_only_without_entry_levels(self):
        bridge = self.bridge_ok("M15")
        bridge["snapshots"]["M15"].update({
            "price": 100.5,
            "confirmed": False,
            "robotFresh": True,
            "robotV12": {
                "signal": "WAIT",
                "planTimeframe": "M15",
                "strategy": "DAY",
                "entryTimeframe": "M5",
                "confirmed": False,
                "entryTriggered": False,
                "candidatePlan": {
                    "direction": "LONG", "score": 65,
                    "entry": 100, "sl": 95, "tp1": 110, "tp2": 115,
                    "entryZoneLow": 99, "entryZoneHigh": 101, "entryDecision": 100,
                    "strategy": "DAY", "entryTimeframe": "M5",
                    "confirmed": False, "entryTriggered": False,
                },
            },
        })
        with tempfile.TemporaryDirectory() as runner_temp, \
             patch.dict(os.environ, {"RUNNER_TEMP": runner_temp}), \
             patch.object(ab, "fetch_tv_mtf", side_effect=[bridge, self.bridge_ok("H4")]), \
             patch.object(ab, "cme_ouvert", return_value=True):
            rendered = ab.texte_diag(str(OWNER_ID))
        self.assertIn("CANDIDAT PINE NON CONFIRMÉ • LONG • 65/100 • DAY/M5", rendered)
        self.assertIn("Aucune entrée autorisée", rendered)
        self.assertNotIn("Entrée 100", rendered)
        self.assertNotIn("SL 95", rendered)
        self.assertNotIn("TP1 110", rendered)

    def test_diag_distinguishes_commentator_bias_from_missing_pine_candidate(self):
        bridge = self.bridge_ok("M15")
        bridge["snapshots"]["M15"].update({
            "price": 100.5,
            "confirmed": False,
            "robotFresh": True,
            "robotV12": {
                "signal": "WAIT",
                "verdict": "ATTENTE — biais candidat LONG",
                "planTimeframe": "M15",
                "strategy": "DAY",
                "entryTimeframe": "M5",
                "confirmed": False,
                "entryTriggered": False,
            },
        })
        with tempfile.TemporaryDirectory() as runner_temp, \
             patch.dict(os.environ, {"RUNNER_TEMP": runner_temp}), \
             patch.object(ab, "fetch_tv_mtf", side_effect=[bridge, self.bridge_ok("H4")]), \
             patch.object(ab, "cme_ouvert", return_value=True):
            rendered = ab.texte_diag(str(OWNER_ID))
        self.assertIn("aucun candidat Pine M15 explicite transmis", rendered)
        self.assertIn("biais commentateur ne vaut pas un plan", rendered)
        self.assertNotIn("CANDIDAT PINE NON CONFIRMÉ", rendered)

    def test_diag_rejects_bad_sl_geometry_instead_of_reporting_entry_ready(self):
        bridge = self.bridge_ok("M15")
        bridge["snapshots"]["M15"].update({
            "price": 100.5, "confirmed": True, "robotFresh": True,
            "robotV12": {
                "planTimeframe": "M15", "strategy": "SCALPING", "entryTimeframe": "M1",
                "signal": "LONG", "confirmed": True, "entryTriggered": True,
                "entry": 100, "sl": 105, "tp1": 110, "tp2": 115,
                "entryZoneLow": 99, "entryZoneHigh": 101, "entryDecision": 100,
                "entryBarTime": 1795430000000, "entryBarOpen": 100,
                "entryBarHigh": 101, "entryBarLow": 99, "entryBarClose": 100.5,
            },
        })
        with tempfile.TemporaryDirectory() as runner_temp, \
             patch.dict(os.environ, {"RUNNER_TEMP": runner_temp}), \
             patch.object(ab, "fetch_tv_mtf", side_effect=[bridge, bridge]), \
             patch.object(ab, "cme_ouvert", return_value=True):
            rendered = ab.texte_diag(str(OWNER_ID))
        self.assertIn("SIGNAL EN ATTENTE", rendered)
        self.assertIn("géométrie zone / entrée / SL / TP incohérente", rendered)
        self.assertNotIn("GARDES DU PLAN OK", rendered)

    def test_diag_includes_telegram_delivery_counters(self):
        with tempfile.TemporaryDirectory() as runner_temp, \
             patch.dict(os.environ, {"RUNNER_TEMP": runner_temp}), \
             patch.dict(ab.TELEGRAM_AUDIT, {
                 "messages_sent": 5, "signal_plans_sent": 2, "api_errors": 1,
                 "fast_events_received": 4, "fast_events_routed": 2,
                 "fast_events_rejected": 1, "fast_events_dropped": 1,
                 "last_fast_event": {"market": "BTC", "state": "ENTRY_READY", "at": time.time() - 12},
                 "pull_blocks": {"sendMessage": 1},
             }), \
             patch.object(ab, "fetch_tv_mtf", side_effect=[self.bridge_ok("M15"), self.bridge_ok("H4")]), \
             patch.object(ab, "cme_ouvert", return_value=True), \
             patch.object(ab, "FAST_LAYER_THREAD", None):
            rendered = ab.texte_diag(str(OWNER_ID))
        self.assertIn("messages API acceptés 5", rendered)
        self.assertIn("plans Entry/SL/TP acceptés par Telegram 2", rendered)
        self.assertIn("erreurs API 1", rendered)
        self.assertIn("blocages pull 1", rendered)
        self.assertIn("Détecteur rapide : ARRÊTÉ • reçus 4 • routés 2 • rejetés 1 • perdus 1", rendered)
        self.assertIn("dernier BTC/ENTRY_READY", rendered)

    def test_diag_renders_btc_and_gold_counters_read_only(self):
        with tempfile.TemporaryDirectory() as runner_temp:
            path = self.diag_file(runner_temp)
            diagnostic = {
                "version": 1,
                "startedAtMs": 1795430000000,
                "updatedAtMs": 1795431000000,
                "triggerStale": {
                    "BTCUSD": {
                        "count": 3,
                        "lastAtMs": 1795430990000,
                        "lastAgeMs": 720000,
                        "lastThresholdMs": 630000,
                        "lastEntryTfMs": 300000,
                    },
                    "XAUUSD": {
                        "count": 1,
                        "lastAtMs": 1795430980000,
                        "lastAgeMs": 900000,
                        "lastThresholdMs": 7230000,
                        "lastEntryTfMs": 3600000,
                    },
                },
            }
            with open(path, "w", encoding="utf-8") as stream:
                json.dump(diagnostic, stream)
            before = Path(path).read_text(encoding="utf-8")
            with patch.dict(os.environ, {"RUNNER_TEMP": runner_temp}), patch.object(ab, "fetch_tv_mtf", side_effect=[self.bridge_ok("M15"), self.bridge_ok("H4")]), patch.object(ab, "cme_ouvert", return_value=True):
                rendered = ab.texte_diag(str(OWNER_ID))
            after = Path(path).read_text(encoding="utf-8")
            self.assertIn("BTC", rendered)
            self.assertIn("GOLD", rendered)
            self.assertIn("3", rendered)
            self.assertIn("1", rendered)
            self.assertIn("720", rendered)
            self.assertIn("630", rendered)
            self.assertTrue("lecture seule" in rendered.lower() or "read-only" in rendered.lower())
            self.assertIn("BTC : BRIDGE CONNECTÉ", rendered)
            self.assertIn("GOLD : BRIDGE CONNECTÉ", rendered)
            self.assertIn("MTF 6/6", rendered)
            self.assertEqual(after, before)

    def test_diag_missing_stale_file_does_not_claim_bridge_is_down(self):
        with tempfile.TemporaryDirectory() as runner_temp, patch.dict(os.environ, {"RUNNER_TEMP": runner_temp}), patch.object(ab, "fetch_tv_mtf", side_effect=[self.bridge_ok("M15"), self.bridge_ok("H4")]), patch.object(ab, "cme_ouvert", return_value=True):
            rendered = ab.texte_diag(str(OWNER_ID))
        self.assertIn("aucun rejet stale", rendered.lower())
        self.assertIn("BTC : BRIDGE CONNECTÉ", rendered)
        self.assertIn("GOLD : BRIDGE CONNECTÉ", rendered)
        self.assertNotIn("bridge ne s'est pas démarré", rendered.lower())

    def test_diag_corrupt_file_returns_safe_message_without_raising(self):
        with tempfile.TemporaryDirectory() as runner_temp:
            with open(self.diag_file(runner_temp), "w", encoding="utf-8") as stream:
                stream.write("{not-json")
            with patch.dict(os.environ, {"RUNNER_TEMP": runner_temp}), patch.object(ab, "fetch_tv_mtf", side_effect=[self.bridge_ok("M15"), self.bridge_ok("H4")]), patch.object(ab, "cme_ouvert", return_value=True):
                rendered = ab.texte_diag(str(OWNER_ID))
        self.assertIn("illisible", rendered.lower())
        self.assertIn("BTC : BRIDGE CONNECTÉ", rendered)
        self.assertIn("GOLD : BRIDGE CONNECTÉ", rendered)

    def test_diag_shows_bridge_unavailable_for_each_market(self):
        unavailable = {"available": False, "reason": "bridge inaccessible", "snapshots": {}}
        with tempfile.TemporaryDirectory() as runner_temp, patch.dict(os.environ, {"RUNNER_TEMP": runner_temp}), patch.object(ab, "fetch_tv_mtf", side_effect=[unavailable, unavailable]), patch.object(ab, "cme_ouvert", return_value=True):
            rendered = ab.texte_diag(str(OWNER_ID))
        self.assertIn("BTC : BRIDGE INDISPONIBLE", rendered)
        self.assertIn("GOLD : BRIDGE INDISPONIBLE", rendered)

    def test_diag_marks_bridge_partial_when_one_timeframe_is_stale(self):
        partial = self.bridge_ok()
        partial["snapshots"]["W1"]["fresh"] = False
        with tempfile.TemporaryDirectory() as runner_temp, patch.dict(os.environ, {"RUNNER_TEMP": runner_temp}), patch.object(ab, "fetch_tv_mtf", side_effect=[partial, partial]), patch.object(ab, "cme_ouvert", return_value=True):
            rendered = ab.texte_diag(str(OWNER_ID))
        self.assertIn("BTC : BRIDGE PARTIEL", rendered)
        self.assertIn("GOLD : BRIDGE PARTIEL", rendered)
        self.assertIn("MTF 5/6", rendered)

    def test_diag_owner_private_command_runs_before_first_visit_logic(self):
        state = {"proprio": [OWNER_ID], "prospects": []}
        chats = set()
        update = message_update("/diag@align_mtf_adel_bot")
        with patch.object(ab, "texte_diag", return_value="📊 DIAGNOSTIC TEST") as diagnostic, \
             patch.object(ab, "_envoi_sur", return_value={"ok": True}) as send:
            result = ab.traiter(state, chats, [update])
        self.assertEqual(result, [])
        send.assert_called_once()
        self.assertEqual(str(send.call_args.args[0]), str(OWNER_ID))
        self.assertIn("DIAGNOSTIC TEST", send.call_args.kwargs["text"])
        diagnostic.assert_called_once_with(str(OWNER_ID))
        self.assertEqual(state["prospects"], [])
        self.assertEqual(chats, set())

    def test_diag_denies_non_owner_even_when_free_positions_are_enabled(self):
        visitor_id = OWNER_ID + 1
        state = {"proprio": [OWNER_ID], "prospects": []}
        with patch.object(ab, "POSITIONS_GRATUITES", True), \
             patch.object(ab, "_envoi_sur", return_value={"ok": True}) as send:
            ab.traiter(state, set(), [message_update("/diag", visitor_id, visitor_id)])
        send.assert_called_once()
        self.assertIn("réservée au propriétaire", send.call_args.kwargs["text"].lower())
        self.assertNotIn("TRIGGER_STALE", send.call_args.kwargs["text"])
        self.assertEqual(state["prospects"], [])

    def test_diag_rejects_private_sender_chat_id_mismatch(self):
        state = {"proprio": [OWNER_ID], "prospects": []}
        with patch.object(ab, "_envoi_sur") as send:
            ab.traiter(state, set(), [message_update("/diag", OWNER_ID, OWNER_ID + 5)])
        send.assert_not_called()
        self.assertEqual(state["prospects"], [])

    def test_diag_owner_private_reply_passes_real_telegram_pull_gate(self):
        state = {"proprio": [OWNER_ID], "prospects": []}
        request_update = message_update("/diag@align_mtf_adel_bot")
        with patch.object(ab, "TOKEN", "test-token"), \
             patch.object(ab, "TELEGRAM_PULL_MODE", True), \
             patch.object(ab, "texte_diag", return_value="📊 DIAGNOSTIC TEST"), \
             patch.object(ab, "http_json", return_value={
                 "ok": True, "result": {"message_id": 55}
             }) as http:
            result = ab.traiter(state, set(), [request_update])

        self.assertEqual(result, [])
        http.assert_called_once()
        url, body = http.call_args.args[:2]
        self.assertTrue(url.endswith("/sendMessage"))
        params = urllib.parse.parse_qs(body.decode("utf-8"))
        self.assertEqual(params.get("chat_id"), [str(OWNER_ID)])
        self.assertIn("DIAGNOSTIC TEST", params.get("text", [""])[0])

    def test_diag_in_group_is_ignored_without_public_reply(self):
        state = {"proprio": [OWNER_ID], "prospects": []}
        with patch.object(ab, "_envoi_sur") as send:
            ab.traiter(state, set(), [message_update("/diag", -100123, OWNER_ID, "supergroup")])
        send.assert_not_called()


if __name__ == "__main__":
    unittest.main()
