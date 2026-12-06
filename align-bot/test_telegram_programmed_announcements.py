import datetime as dt
import os
import sys
import time
import unittest
import urllib.parse
from pathlib import Path
from unittest import mock
from zoneinfo import ZoneInfo

sys.path.insert(0, str(Path(__file__).parent))
import align_bot as ab


class ProgrammedAnnouncementDeliveryTests(unittest.TestCase):
    def setUp(self):
        self.old_mode = ab.TELEGRAM_PULL_MODE
        self.old_token = ab.TOKEN
        self.old_state = ab.DERNIER_ETAT
        self.old_current_state = ab._ETAT_COURANT.get("etat")
        self.old_current_chats = ab._ETAT_COURANT.get("chats")
        self.old_context = {
            "chat": getattr(ab.TELEGRAM_PULL_CONTEXT, "annonce_programmee_chat_id", None),
            "text": getattr(ab.TELEGRAM_PULL_CONTEXT, "annonce_programmee_texte", None),
        }
        self.old_retry = dict(ab.TELEGRAM_RETRY_UNTIL)
        self.old_delivered = ab.TELEGRAM_LIVRES[0]
        self.state = {
            "proprio": ["111"],
            "canal": "-100VIP",
            "canaux_marche": {"BTC": "-100BTC", "GOLD": "-100GOLD"},
            "telegram_outbox": [],
            "marches_par_chat": {"111": ["BTC"], "222": ["BTC"]},
        }
        ab.TELEGRAM_PULL_MODE = True
        ab.TOKEN = "test-token"
        ab.DERNIER_ETAT = self.state
        ab._ETAT_COURANT["etat"] = self.state
        ab._ETAT_COURANT["chats"] = {"111", "222"}
        ab.TELEGRAM_RETRY_UNTIL.clear()
        ab.TELEGRAM_PULL_CONTEXT.annonce_programmee_chat_id = None
        ab.TELEGRAM_PULL_CONTEXT.annonce_programmee_texte = None
        ab.TELEGRAM_LIVRES[0] = 0

    def tearDown(self):
        ab.TELEGRAM_PULL_MODE = self.old_mode
        ab.TOKEN = self.old_token
        ab.DERNIER_ETAT = self.old_state
        ab.TELEGRAM_RETRY_UNTIL.clear()
        ab.TELEGRAM_RETRY_UNTIL.update(self.old_retry)
        ab.TELEGRAM_LIVRES[0] = self.old_delivered
        ab.TELEGRAM_PULL_CONTEXT.annonce_programmee_chat_id = self.old_context["chat"]
        ab.TELEGRAM_PULL_CONTEXT.annonce_programmee_texte = self.old_context["text"]
        if self.old_current_state is None:
            ab._ETAT_COURANT.pop("etat", None)
        else:
            ab._ETAT_COURANT["etat"] = self.old_current_state
        if self.old_current_chats is None:
            ab._ETAT_COURANT.pop("chats", None)
        else:
            ab._ETAT_COURANT["chats"] = self.old_current_chats

    def test_calendar_output_is_tagged_for_the_scoped_sender(self):
        now = dt.datetime(2026, 12, 5, 12, 0, tzinfo=ZoneInfo("Europe/Paris")).timestamp()
        with mock.patch.object(ab, "calendrier", return_value=[]), \
             mock.patch.object(ab, "calendrier_connu", return_value=False):
            messages = ab.annonces_et_sessions({}, now, {})
        self.assertTrue(messages)
        self.assertTrue(all(isinstance(message, ab.AnnonceProgrammee) for message in messages))
        self.assertTrue(any("CALENDRIER" in message for message in messages))

    def test_pull_guard_allows_only_exact_marked_owner_or_vip_message(self):
        text = "Scheduled economic announcement"
        ab.TELEGRAM_PULL_CONTEXT.annonce_programmee_chat_id = "111"
        ab.TELEGRAM_PULL_CONTEXT.annonce_programmee_texte = text
        self.assertTrue(ab._telegram_sortant_autorise("sendMessage", {"chat_id": "111", "text": text}))
        self.assertFalse(ab._telegram_sortant_autorise("sendMessage", {"chat_id": "222", "text": text}))
        self.assertFalse(ab._telegram_sortant_autorise("sendMessage", {"chat_id": "-100BTC", "text": text}))
        self.assertFalse(ab._telegram_sortant_autorise("sendMessage", {"chat_id": "111", "text": text + " changed"}))
        self.assertFalse(ab._telegram_sortant_autorise("editMessageText", {"chat_id": "111", "text": text}))

        ab.TELEGRAM_PULL_CONTEXT.annonce_programmee_chat_id = "-100VIP"
        self.assertTrue(ab._telegram_sortant_autorise("sendMessage", {"chat_id": "-100VIP", "text": text}))

    def test_shared_sender_routes_announcement_only_to_owner_and_vip(self):
        text = ab.AnnonceProgrammee("Scheduled economic announcement")
        sent = []

        def fake_telegram(method, **params):
            allowed = ab._telegram_sortant_autorise(method, params)
            sent.append((str(params.get("chat_id")), allowed))
            return {"ok": allowed, "result": {"message_id": 1}}

        with mock.patch.object(ab, "doublon_message", return_value=False), \
             mock.patch.object(ab, "doublon_chaine", return_value=False), \
             mock.patch.object(ab, "deja_sorti", return_value=False), \
             mock.patch.object(ab, "telegram", side_effect=fake_telegram), \
             mock.patch.object(ab, "alerte_gratuite_preparation"), \
             mock.patch.object(ab, "envoyer_prospects"):
            ab._envoyer_envois_telegram(self.state, {"111", "222"}, [text])

        self.assertEqual({cid for cid, _ in sent}, {"111", "-100VIP"})
        self.assertTrue(all(allowed for _, allowed in sent))
        self.assertNotIn("222", {cid for cid, _ in sent})
        self.assertNotIn("-100BTC", {cid for cid, _ in sent})
        self.assertNotIn("-100GOLD", {cid for cid, _ in sent})

    def test_confirmed_entry_reaches_only_its_configured_market_channel(self):
        entry = ab.taguer(
            "🟢 BTC - LONG\n📍 Entrée 65000\n🛑 SL 64000\n🎯 TP1 67000",
            "BTC",
        )
        sent = []
        self.assertTrue(ab.est_entree(entry), repr(entry))
        with mock.patch.object(ab, "DERNIER_ETAT", self.state):
            self.assertEqual(ab.destinataires_message(self.state, set(), entry), ["-100BTC"])
            self.assertTrue(ab._telegram_sortant_autorise(
                "sendMessage", {"chat_id": "-100BTC", "text": str(entry)}
            ))

        def fake_http(url, data=None, **kwargs):
            sent.append((url, urllib.parse.parse_qs(data.decode("utf-8"))))
            return {"ok": True, "result": {"message_id": 88}}

        with mock.patch.object(ab, "doublon_message", return_value=False), \
             mock.patch.object(ab, "doublon_chaine", return_value=False), \
             mock.patch.object(ab, "deja_sorti", return_value=False), \
             mock.patch.object(ab, "alerte_gratuite_preparation"), \
             mock.patch.object(ab, "envoyer_prospects"), \
             mock.patch.object(ab, "http_json", side_effect=fake_http):
            ab._envoyer_envois_telegram(self.state, set(), [entry])

        self.assertEqual(len(sent), 1)
        self.assertTrue(sent[0][0].endswith("/sendMessage"))
        self.assertEqual(sent[0][1]["chat_id"], ["-100BTC"])
        self.assertEqual(ab.TELEGRAM_LIVRES[0], 1)
        self.assertFalse(any("broker" in url.lower() for url, _ in sent))

    def test_429_outbox_retry_restores_scope_and_rechecks_current_recipients(self):
        text = "Scheduled economic announcement"

        with mock.patch.object(ab, "http_json", side_effect=RuntimeError("HTTP Error 429: retry after 30")):
            with self.assertRaises(RuntimeError):
                ab._telegram_envoyer_annonce_programmee("111", text)

        self.assertEqual(len(self.state["telegram_outbox"]), 1)
        self.assertTrue(self.state["telegram_outbox"][0].get("annonce_programmee"))
        self.assertIsNone(ab.TELEGRAM_PULL_CONTEXT.annonce_programmee_chat_id)
        self.assertIsNone(ab.TELEGRAM_PULL_CONTEXT.annonce_programmee_texte)

        ab.TELEGRAM_RETRY_UNTIL.clear()
        self.state["telegram_outbox"][0]["next_t"] = 0
        sent = []

        def fake_http(url, data=None, **kwargs):
            sent.append(urllib.parse.parse_qs(data.decode("utf-8")))
            return {"ok": True, "result": {"message_id": 90}}

        with mock.patch.object(ab, "http_json", side_effect=fake_http):
            self.assertEqual(ab.traiter_file_telegram(self.state, maintenant=time.time() + 60), 1)
        self.assertEqual(len(sent), 1)
        self.assertEqual(sent[0]["chat_id"], ["111"])
        self.assertEqual(self.state["telegram_outbox"], [])
        self.assertIsNone(ab.TELEGRAM_PULL_CONTEXT.annonce_programmee_chat_id)
        self.assertIsNone(ab.TELEGRAM_PULL_CONTEXT.annonce_programmee_texte)

        # A queued announcement cannot be replayed after the owner has been removed.
        with mock.patch.object(ab, "http_json", side_effect=RuntimeError("HTTP Error 429: retry after 30")):
            with self.assertRaises(RuntimeError):
                ab._telegram_envoyer_annonce_programmee("111", text)
        self.assertEqual(len(self.state["telegram_outbox"]), 1)
        self.state["proprio"] = []
        self.state["canal"] = ""
        ab.TELEGRAM_RETRY_UNTIL.clear()
        self.state["telegram_outbox"][0]["next_t"] = 0
        with mock.patch.object(ab, "http_json") as forbidden_network:
            self.assertEqual(ab.traiter_file_telegram(self.state, maintenant=time.time() + 60), 0)
        forbidden_network.assert_not_called()
        self.assertEqual(self.state["telegram_outbox"], [])


if __name__ == "__main__":
    unittest.main()
