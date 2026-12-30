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

    def test_battement_uses_worker_webhook_time_not_bridge_poll_time(self):
        now = 1_798_634_000
        with tempfile.TemporaryDirectory() as dossier:
            relay_path = os.path.join(dossier, "align_relais_etat.json")
            with open(relay_path, "w", encoding="utf-8") as f:
                json.dump({
                    "t": now,
                    "relais": {"BTCUSD": "ok", "XAUUSD": "ok"},
                    "webhook": {"BTCUSD": (now - 17 * 3600) * 1000,
                                "XAUUSD": (now - 60) * 1000},
                }, f)
            state = {
                "lu": {"BTC": now, "GOLD": now},
                # Le bridge relit des événements anciens à chaque polling : ce temps ne vaut pas réception.
                "recu": {"BTC": now, "GOLD": now},
                "evt": {}, "livre": {},
            }
            with (
                patch.object(ab, "RELAIS_ETAT", relay_path),
                patch.object(ab, "CHAINE", state),
                patch.object(ab, "mode_tableau_canonique", return_value=True),
                patch.object(ab, "cme_ouvert", return_value=True),
            ):
                texte, souci = ab.etat_battement(now)

        self.assertTrue(souci)
        self.assertIn("BTC : derniere alerte il y a 17 h", texte)
        self.assertIn("Alerte TradingView recue : il y a 17 h", texte)
        self.assertIn("Lue par le robot : jamais", texte)
        self.assertIn("Message livre sur Telegram : jamais", texte)
        self.assertIn("CHAINE : QUELQUE CHOSE CLOCHE", texte)

    def test_diag_reports_only_tableau_bridge_and_current_motor(self):
        now = 1_795_431_000
        expected = ab.align_tableau_source.version_attendue()
        state = {"lu": {"BTC": now, "GOLD": now}, "recu": {"BTC": now - 15, "GOLD": now - 20}}
        btc = [{"marche": "BTC", "evenement": "PLAN", "moteur": expected, "recu_ms": (now - 15) * 1000}]
        gold = [{"marche": "GOLD", "evenement": "ZONE_APPROCHEE", "moteur": expected, "recu_ms": (now - 20) * 1000}]
        with patch.object(ab, "CHAINE", state), patch.object(ab, "lire_tableau", side_effect=[btc, gold]) as read, \
             patch.object(ab.time, "time", return_value=now), patch.object(ab, "cme_ouvert", return_value=True), \
             patch.object(ab, "FAST_LAYER_THREAD", None):
            rendered = ab.texte_diag(str(OWNER_ID))
        self.assertEqual([c.args[0] for c in read.call_args_list], ["BTC", "GOLD"])
        self.assertIn("BTC : TABLEAU BRIDGE CONNECTÉ", rendered)
        self.assertIn("GOLD : TABLEAU BRIDGE CONNECTÉ", rendered)
        self.assertIn("moteur " + expected, rendered)
        self.assertNotIn("MTF", rendered)
        self.assertNotIn("ROBOT V12", rendered)

    def test_diag_signale_et_bloque_un_moteur_perime(self):
        now = 1_795_431_000
        state = {"lu": {"BTC": now, "GOLD": now}, "recu": {"BTC": now - 10, "GOLD": now - 20}}
        stale = [{"marche": "BTC", "evenement": "PLAN", "moteur": "M1-20261228-65", "recu_ms": (now - 10) * 1000}]
        with patch.object(ab, "CHAINE", state), patch.object(ab, "lire_tableau", side_effect=[stale, []]), \
             patch.object(ab.time, "time", return_value=now), patch.object(ab, "cme_ouvert", return_value=True), \
             patch.object(ab, "FAST_LAYER_THREAD", None):
            rendered = ab.texte_diag(str(OWNER_ID))
        self.assertIn("VERSION PÉRIMÉE", rendered)
        self.assertIn("nouvel événement bloqué", rendered)

    def test_diag_signale_un_bridge_tableau_non_configure(self):
        now = 1_795_431_000
        with patch.object(ab, "CHAINE", {"lu": {}, "recu": {}}), patch.object(ab, "lire_tableau", return_value=[]), \
             patch.object(ab.time, "time", return_value=now), patch.object(ab, "cme_ouvert", return_value=True), \
             patch.object(ab, "FAST_LAYER_THREAD", None):
            rendered = ab.texte_diag(str(OWNER_ID))
        self.assertIn("BTC : TABLEAU BRIDGE NON CONFIGURÉ", rendered)
        self.assertIn("GOLD : TABLEAU BRIDGE NON CONFIGURÉ", rendered)

    def test_diag_includes_telegram_delivery_counters(self):
        now = 1_795_431_000
        state = {"lu": {"BTC": now, "GOLD": now}, "recu": {}}
        with tempfile.TemporaryDirectory() as runner_temp, \
             patch.dict(os.environ, {"RUNNER_TEMP": runner_temp}), \
             patch.dict(ab.TELEGRAM_AUDIT, {
                 "messages_sent": 5, "signal_plans_sent": 2, "api_errors": 1,
                 "fast_events_received": 4, "fast_events_routed": 2,
                 "fast_events_rejected": 1, "fast_events_dropped": 1,
                 "last_fast_event": {"market": "BTC", "state": "ENTRY_READY", "at": now - 12},
                 "pull_blocks": {"sendMessage": 1},
             }), patch.object(ab, "CHAINE", state), patch.object(ab, "lire_tableau", return_value=[]), \
             patch.object(ab.time, "time", return_value=now), patch.object(ab, "cme_ouvert", return_value=True), \
             patch.object(ab, "FAST_LAYER_THREAD", None):
            rendered = ab.texte_diag(str(OWNER_ID))
        self.assertIn("messages API acceptés 5", rendered)
        self.assertIn("plans Entry/SL/TP acceptés par Telegram 2", rendered)
        self.assertIn("erreurs API 1", rendered)
        self.assertIn("blocages pull 1", rendered)
        self.assertIn("Détecteur rapide : ARRÊTÉ • reçus 4 • routés 2 • rejetés 1 • perdus 1", rendered)
        self.assertIn("dernier BTC/ENTRY_READY", rendered)

    def test_diag_renders_btc_and_gold_counters_read_only(self):
        now = 1_795_431_000
        state = {"lu": {"BTC": now, "GOLD": now}, "recu": {}}
        with tempfile.TemporaryDirectory() as runner_temp:
            path = self.diag_file(runner_temp)
            diagnostic = {
                "version": 1, "startedAtMs": 1795430000000, "updatedAtMs": 1795431000000,
                "triggerStale": {
                    "BTCUSD": {"count": 3, "lastAtMs": 1795430990000, "lastAgeMs": 720000, "lastThresholdMs": 630000, "lastEntryTfMs": 300000},
                    "XAUUSD": {"count": 1, "lastAtMs": 1795430980000, "lastAgeMs": 900000, "lastThresholdMs": 7230000, "lastEntryTfMs": 3600000},
                },
            }
            with open(path, "w", encoding="utf-8") as stream:
                json.dump(diagnostic, stream)
            before = Path(path).read_text(encoding="utf-8")
            with patch.dict(os.environ, {"RUNNER_TEMP": runner_temp}), patch.object(ab, "CHAINE", state), \
                 patch.object(ab, "lire_tableau", return_value=[]), patch.object(ab.time, "time", return_value=now), \
                 patch.object(ab, "cme_ouvert", return_value=True), patch.object(ab, "FAST_LAYER_THREAD", None):
                rendered = ab.texte_diag(str(OWNER_ID))
            after = Path(path).read_text(encoding="utf-8")
            self.assertIn("BTC", rendered)
            self.assertIn("GOLD", rendered)
            self.assertIn("3", rendered)
            self.assertIn("1", rendered)
            self.assertIn("720", rendered)
            self.assertIn("630", rendered)
            self.assertIn("lecture seule", rendered.lower())
            self.assertIn("BTC : TABLEAU BRIDGE CONNECTÉ", rendered)
            self.assertIn("GOLD : TABLEAU BRIDGE CONNECTÉ", rendered)
            self.assertNotIn("MTF", rendered)
            self.assertEqual(after, before)

    def test_diag_missing_stale_file_does_not_claim_bridge_is_down(self):
        now = 1_795_431_000
        state = {"lu": {"BTC": now, "GOLD": now}, "recu": {}}
        with tempfile.TemporaryDirectory() as runner_temp, patch.dict(os.environ, {"RUNNER_TEMP": runner_temp}), \
             patch.object(ab, "CHAINE", state), patch.object(ab, "lire_tableau", return_value=[]), \
             patch.object(ab.time, "time", return_value=now), patch.object(ab, "cme_ouvert", return_value=True), \
             patch.object(ab, "FAST_LAYER_THREAD", None):
            rendered = ab.texte_diag(str(OWNER_ID))
        self.assertIn("aucun rejet stale", rendered.lower())
        self.assertIn("BTC : TABLEAU BRIDGE CONNECTÉ", rendered)
        self.assertIn("GOLD : TABLEAU BRIDGE CONNECTÉ", rendered)
        self.assertNotIn("bridge ne s'est pas démarré", rendered.lower())

    def test_diag_corrupt_file_returns_safe_message_without_raising(self):
        now = 1_795_431_000
        state = {"lu": {"BTC": now, "GOLD": now}, "recu": {}}
        with tempfile.TemporaryDirectory() as runner_temp:
            with open(self.diag_file(runner_temp), "w", encoding="utf-8") as stream:
                stream.write("{not-json")
            with patch.dict(os.environ, {"RUNNER_TEMP": runner_temp}), patch.object(ab, "CHAINE", state), \
                 patch.object(ab, "lire_tableau", return_value=[]), patch.object(ab.time, "time", return_value=now), \
                 patch.object(ab, "cme_ouvert", return_value=True), patch.object(ab, "FAST_LAYER_THREAD", None):
                rendered = ab.texte_diag(str(OWNER_ID))
        self.assertIn("illisible", rendered.lower())
        self.assertIn("BTC : TABLEAU BRIDGE CONNECTÉ", rendered)
        self.assertIn("GOLD : TABLEAU BRIDGE CONNECTÉ", rendered)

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
