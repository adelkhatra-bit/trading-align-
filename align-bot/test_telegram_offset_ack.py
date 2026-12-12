"""Régressions : getUpdates ne doit confirmer aucun lot avant dispatch et sauvegarde."""
import queue
import threading
import unittest
from unittest.mock import patch

import align_bot as ab


class TelegramOffsetAcknowledgementTests(unittest.TestCase):
    def setUp(self):
        ab.TELEGRAM_POLL_STOP.clear()
        ab.TELEGRAM_BATCH_PENDING.clear()
        ab.TELEGRAM_BATCH_PROCESSED.clear()
        ab.TELEGRAM_PULL_CONTEXT.chat_id = None
        ab.TELEGRAM_PULL_CONTEXT.private = False
        while True:
            try:
                ab.TELEGRAM_UPDATES.get_nowait()
            except queue.Empty:
                break

    def tearDown(self):
        ab.TELEGRAM_POLL_STOP.clear()
        ab.TELEGRAM_BATCH_PENDING.clear()
        ab.TELEGRAM_BATCH_PROCESSED.clear()
        while True:
            try:
                ab.TELEGRAM_UPDATES.get_nowait()
            except queue.Empty:
                break

    @staticmethod
    def update(update_id=77):
        return {
            "update_id": update_id,
            "message": {
                "chat": {"id": 7, "type": "private"},
                "from": {"id": 7},
                "text": "test message",
            },
        }

    def test_next_getupdates_waits_until_dispatch_and_state_save(self):
        state = {"offset": 77}
        first_poll = threading.Event()
        second_poll = threading.Event()
        calls = []

        def fake_telegram(method, **params):
            if method != "getUpdates":
                return {"ok": True}
            calls.append(params.get("offset"))
            if len(calls) == 1:
                first_poll.set()
                return {"result": [self.update()]}
            second_poll.set()
            ab.TELEGRAM_POLL_STOP.set()
            return {"result": []}

        with patch.object(ab, "TOKEN", "test-token"), \
             patch.object(ab, "telegram", side_effect=fake_telegram), \
             patch.object(ab, "renvoyer_clavier_sur_interaction"), \
             patch.object(ab, "_traiter_lecture_rapide", return_value=False):
            poller = threading.Thread(target=ab.boucle_polling_telegram, args=(state, set()))
            poller.start()
            self.assertTrue(first_poll.wait(2))
            self.assertTrue(ab.TELEGRAM_BATCH_PENDING.wait(2))
            queued = ab.TELEGRAM_UPDATES.get(timeout=2)
            self.assertEqual(queued["update_id"], 77)

            # Tant que le dispatcher n'a pas persisté l'offset, aucun second getUpdates.
            self.assertEqual(calls, [77])
            self.assertFalse(second_poll.is_set())

            state["offset"] = 78  # offset avancé par traiter(), puis sauvegardé par sauver_etat()
            ab.confirmer_batch_telegram_persiste()
            self.assertTrue(second_poll.wait(2))
            poller.join(2)
            self.assertFalse(poller.is_alive())

        self.assertEqual(calls, [77, 78])
        self.assertFalse(ab.TELEGRAM_BATCH_PENDING.is_set())
        self.assertTrue(ab.TELEGRAM_BATCH_PROCESSED.is_set())

    def test_partial_enqueue_cannot_release_batch_before_all_updates_are_queued(self):
        state = {"offset": 77}
        first_put = threading.Event()
        release_second_put = threading.Event()
        second_poll = threading.Event()
        calls = []

        class GatedQueue(queue.Queue):
            def put(self, item, block=True, timeout=None):
                super().put(item, block, timeout)
                if item.get("update_id") == 77:
                    first_put.set()
                    release_second_put.wait(2)

        gated_queue = GatedQueue()

        def fake_telegram(method, **params):
            if method != "getUpdates":
                return {"ok": True}
            calls.append(params.get("offset"))
            if len(calls) == 1:
                return {"result": [self.update(77), self.update(78)]}
            second_poll.set()
            ab.TELEGRAM_POLL_STOP.set()
            return {"result": []}

        with patch.object(ab, "TOKEN", "test-token"), \
             patch.object(ab, "telegram", side_effect=fake_telegram), \
             patch.object(ab, "TELEGRAM_UPDATES", gated_queue), \
             patch.object(ab, "renvoyer_clavier_sur_interaction"), \
             patch.object(ab, "_traiter_lecture_rapide", return_value=False):
            poller = threading.Thread(target=ab.boucle_polling_telegram, args=(state, set()))
            poller.start()
            self.assertTrue(first_put.wait(2))

            # Une sauvegarde prématurée après le premier item ne doit pas libérer le lot.
            state["offset"] = 78
            ab.confirmer_batch_telegram_persiste()
            self.assertFalse(ab.TELEGRAM_BATCH_PENDING.is_set())
            self.assertFalse(ab.TELEGRAM_BATCH_PROCESSED.is_set())
            self.assertEqual(calls, [77])

            release_second_put.set()
            self.assertTrue(ab.TELEGRAM_BATCH_PENDING.wait(2))
            self.assertEqual(gated_queue.qsize(), 2)

            # Le dispatcher traite et sauvegarde les deux updates avant de confirmer.
            state["offset"] = 79
            ab.confirmer_batch_telegram_persiste()
            self.assertTrue(second_poll.wait(2))
            poller.join(2)
            self.assertFalse(poller.is_alive())

        self.assertEqual(calls, [77, 79])

    def test_shutdown_before_dispatch_does_not_confirm_pending_update(self):
        state = {"offset": 77}
        calls = []
        update = self.update()

        def fake_telegram(method, **params):
            if method == "getUpdates":
                calls.append(params.get("offset"))
                ab.TELEGRAM_POLL_STOP.set()
                return {"result": [update]}
            return {"ok": True}

        with patch.object(ab, "TOKEN", "test-token"), \
             patch.object(ab, "telegram", side_effect=fake_telegram), \
             patch.object(ab, "renvoyer_clavier_sur_interaction"), \
             patch.object(ab, "_traiter_lecture_rapide", return_value=False):
            ab.boucle_polling_telegram(state, set())

        self.assertEqual(calls, [77])
        self.assertTrue(ab.TELEGRAM_BATCH_PENDING.is_set())
        self.assertFalse(ab.TELEGRAM_BATCH_PROCESSED.is_set())
        self.assertEqual(ab.TELEGRAM_UPDATES.get_nowait()["update_id"], 77)
        self.assertEqual(state["offset"], 77)

    def test_confirmation_without_pending_batch_is_a_noop(self):
        ab.confirmer_batch_telegram_persiste()
        self.assertFalse(ab.TELEGRAM_BATCH_PENDING.is_set())
        self.assertFalse(ab.TELEGRAM_BATCH_PROCESSED.is_set())


if __name__ == "__main__":
    unittest.main()


class ConfirmationPrematureeSansDoublon(unittest.TestCase):
    """Régression doublons : un lot confirmé avant d'être traité ne doit pas être redemandé à Telegram."""

    def setUp(self):
        ab.TELEGRAM_POLL_STOP.clear()
        ab.TELEGRAM_BATCH_PENDING.clear()
        ab.TELEGRAM_BATCH_PROCESSED.clear()
        while not ab.TELEGRAM_UPDATES.empty():
            ab.TELEGRAM_UPDATES.get_nowait()

    def tearDown(self):
        ab.TELEGRAM_POLL_STOP.clear()
        ab.TELEGRAM_BATCH_PENDING.clear()
        ab.TELEGRAM_BATCH_PROCESSED.clear()
        while not ab.TELEGRAM_UPDATES.empty():
            ab.TELEGRAM_UPDATES.get_nowait()

    def test_confirmation_avant_traitement_ne_redemande_pas_le_lot(self):
        state = {"offset": 77}
        calls = []
        second_poll = threading.Event()

        def fake_telegram(method, **params):
            if method != "getUpdates":
                return {"ok": True}
            calls.append(params.get("offset"))
            if len(calls) == 1:
                return {"result": [{"update_id": 77, "message": {"message_id": 1, "text": "📡 Mes marchés",
                                                                  "chat": {"id": 42, "type": "private"}}}]}
            second_poll.set()
            ab.TELEGRAM_POLL_STOP.set()
            return {"result": []}

        with patch.object(ab, "TOKEN", "test-token"), \
             patch.object(ab, "telegram", side_effect=fake_telegram), \
             patch.object(ab, "renvoyer_clavier_sur_interaction"), \
             patch.object(ab, "_traiter_lecture_rapide", return_value=False):
            poller = threading.Thread(target=ab.boucle_polling_telegram, args=(state, set()))
            poller.start()
            self.assertTrue(ab.TELEGRAM_BATCH_PENDING.wait(2))

            # Le tour principal confirme alors que l'update 77 n'est pas encore traité (offset inchangé).
            ab.confirmer_batch_telegram_persiste()
            self.assertFalse(second_poll.wait(0.8))
            self.assertEqual(calls, [77])          # pas de seconde lecture du même lot
            self.assertTrue(ab.TELEGRAM_BATCH_PENDING.is_set())

            # Le tour suivant traite réellement l'update puis confirme.
            ab.TELEGRAM_UPDATES.get_nowait()
            state["offset"] = 78
            ab.confirmer_batch_telegram_persiste()
            self.assertTrue(second_poll.wait(2))
            poller.join(2)

        self.assertEqual(calls, [77, 78])
