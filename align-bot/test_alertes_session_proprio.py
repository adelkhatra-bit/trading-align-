"""Réintégration des ouvertures de marché : envoyées au seul propriétaire, jamais aux abonnés ni à la chaîne."""
import unittest
from unittest.mock import patch

import align_bot as ab


class AlertesSessionProprioTests(unittest.TestCase):
    def setUp(self):
        self._mode = patch.object(ab, "TELEGRAM_PULL_MODE", True)
        self._etat = patch.object(ab, "DERNIER_ETAT", {"proprio": ["111"]})
        self._mode.start()
        self._etat.start()

    def tearDown(self):
        self._etat.stop()
        self._mode.stop()
        ab.TELEGRAM_PULL_CONTEXT.alertes_session_proprio = False

    def test_owner_gets_session_alert_only_while_flag_is_on(self):
        ab.TELEGRAM_PULL_CONTEXT.alertes_session_proprio = True
        self.assertTrue(ab._telegram_sortant_autorise("sendMessage", {"chat_id": "111", "text": "🔔 Tokyo ouvre dans 15 min"}))
        ab.TELEGRAM_PULL_CONTEXT.alertes_session_proprio = False
        self.assertFalse(ab._telegram_sortant_autorise("sendMessage", {"chat_id": "111", "text": "🔔 Tokyo ouvre dans 15 min"}))

    def test_subscribers_and_channel_stay_blocked_even_with_flag(self):
        ab.TELEGRAM_PULL_CONTEXT.alertes_session_proprio = True
        self.assertFalse(ab._telegram_sortant_autorise("sendMessage", {"chat_id": "222", "text": "x"}))
        self.assertFalse(ab._telegram_sortant_autorise("sendMessage", {"chat_id": "-100999", "text": "x"}))


if __name__ == "__main__":
    unittest.main()
