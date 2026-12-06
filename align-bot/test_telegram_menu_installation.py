"""Tests de configuration du menu Telegram et de migration du clavier."""
import io
import unittest
import urllib.parse
from contextlib import redirect_stdout
from unittest.mock import patch

import align_bot as ab


class TelegramMenuInstallationTests(unittest.TestCase):
    def test_both_language_command_menus_use_the_authorized_setup_route(self):
        etat = {}
        calls = []

        def fake_http(url, data=None, **kwargs):
            method = url.rsplit("/", 1)[-1]
            params = urllib.parse.parse_qs((data or b"").decode("utf-8"))
            calls.append((method, params))
            return {"ok": True, "result": True}

        with patch.object(ab, "TOKEN", "test-token"), \
             patch.object(ab, "TELEGRAM_PULL_MODE", True), \
             patch.object(ab, "http_json", side_effect=fake_http):
            ab.installer_menu(etat)

        self.assertEqual(etat.get("menu"), 12)
        command_calls = [(method, params) for method, params in calls if method == "setMyCommands"]
        self.assertEqual(len(command_calls), 2)
        self.assertNotIn("language_code", command_calls[0][1])
        self.assertEqual(command_calls[1][1].get("language_code"), ["en"])
        self.assertTrue(all(method in {
            "setMyCommands", "setChatMenuButton", "setMyShortDescription", "setMyDescription"
        } for method, _ in calls))

    def test_failed_english_menu_installation_is_not_marked_complete(self):
        etat = {}
        calls = []

        def fake_http(url, data=None, **kwargs):
            method = url.rsplit("/", 1)[-1]
            params = urllib.parse.parse_qs((data or b"").decode("utf-8"))
            calls.append((method, params))
            if method == "setMyCommands" and params.get("language_code") == ["en"]:
                return {"ok": False, "description": "Forbidden"}
            return {"ok": True, "result": True}

        output = io.StringIO()
        with patch.object(ab, "TOKEN", "test-token"), \
             patch.object(ab, "TELEGRAM_PULL_MODE", True), \
             patch.object(ab, "http_json", side_effect=fake_http), \
             redirect_stdout(output):
            ab.installer_menu(etat)

        self.assertNotEqual(etat.get("menu"), 12)
        self.assertIn("TELEGRAM_MENU_INSTALL_FAILED", output.getvalue())
        self.assertEqual(len([1 for method, params in calls if method == "setMyCommands"]), 2)

    def test_keyboard_migration_logs_api_reason_and_retries_until_success(self):
        etat = {"clavier_v": {}}
        output = io.StringIO()
        with patch.object(ab, "TOKEN", "test-token"), \
             patch.object(ab, "_envoi_sur", return_value={
                 "ok": False, "description": "Forbidden: bot was blocked by the user"
             }), redirect_stdout(output):
            ab.renvoyer_claviers(etat, {"chat-test"}, uniquement_chats=True)

        self.assertNotIn("chat-test", etat["clavier_v"])
        self.assertIn("reason=Forbidden: bot was blocked by the user", output.getvalue())

        with patch.object(ab, "TOKEN", "test-token"), \
             patch.object(ab, "_envoi_sur", return_value={"ok": True, "result": {"message_id": 1}}):
            ab.renvoyer_claviers(etat, {"chat-test"}, uniquement_chats=True)
        self.assertEqual(etat["clavier_v"]["chat-test"], ab.CLAVIER_VERSION)


if __name__ == "__main__":
    unittest.main()
