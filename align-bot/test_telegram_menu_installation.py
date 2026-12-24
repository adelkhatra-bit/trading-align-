"""Tests de configuration du menu Telegram et de migration du clavier."""
import ast
import io
import inspect
import json
import pathlib
import re
import unittest
import urllib.parse
from contextlib import redirect_stdout
from unittest.mock import patch

import align_bot as ab


class TelegramMenuInstallationTests(unittest.TestCase):
    def test_both_language_command_menus_use_the_authorized_setup_route(self):
        etat = {"menu": 12}  # ancien menu : doit etre re-installe apres le correctif FR/EN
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

        self.assertEqual(etat.get("menu"), ab.MENU_COMMANDS_VERSION)
        command_calls = [(method, params) for method, params in calls if method == "setMyCommands"]
        self.assertEqual(len(command_calls), 2)
        self.assertNotIn("language_code", command_calls[0][1])
        self.assertEqual(command_calls[1][1].get("language_code"), ["en"])
        for _, params in command_calls:
            for item in json.loads(params["commands"][0]):
                command = item["command"]
                self.assertTrue(command == "boutons" or "/" + command in ab.COMMANDES,
                                f"commande Telegram sans gestionnaire : /{command}")
        self.assertTrue(all(method in {
            "setMyCommands", "setChatMenuButton", "setMyShortDescription", "setMyDescription"
        } for method, _ in calls))

    def test_failed_english_menu_installation_is_not_marked_complete(self):
        etat = {"menu": 12}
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

        self.assertEqual(etat.get("menu"), 12)
        self.assertIn("TELEGRAM_MENU_INSTALL_FAILED", output.getvalue())
        self.assertEqual(len([1 for method, params in calls if method == "setMyCommands"]), 2)

    def test_current_command_menu_version_is_not_reinstalled(self):
        etat = {"menu": ab.MENU_COMMANDS_VERSION}
        with patch.object(ab, "_telegram_configuration_bot") as setup:
            ab.installer_menu(etat)
        setup.assert_not_called()

    def test_every_registered_callback_prefix_has_a_real_dispatch_branch(self):
        def prefixes(function):
            tree = ast.parse(inspect.getsource(function))
            found = set()
            for node in ast.walk(tree):
                if not isinstance(node, ast.Compare):
                    continue
                if not isinstance(node.left, ast.Name) or node.left.id != "choix":
                    continue
                for operator, comparator in zip(node.ops, node.comparators):
                    if not isinstance(operator, (ast.Eq, ast.In, ast.NotIn)):
                        continue
                    values = comparator.elts if isinstance(comparator, (ast.Tuple, ast.List, ast.Set)) else [comparator]
                    for value in values:
                        if isinstance(value, ast.Constant) and isinstance(value.value, str):
                            found.add(value.value)
            return found

        handled = prefixes(ab.traiter) | prefixes(ab.live_callback)
        missing = set(ab.TELEGRAM_CALLBACK_HANDLER_PREFIXES) - handled
        self.assertEqual(missing, set(), f"callbacks déclarés sans branche : {sorted(missing)}")

    def test_every_generated_inline_button_prefix_is_registered(self):
        source_path = pathlib.Path(inspect.getsourcefile(ab))
        source = source_path.read_text(encoding="utf-8")
        generated = set(re.findall(
            r"""callback_data["']?\s*:\s*f?["']([A-Za-z0-9_]+):""",
            source,
        ))
        registered = set(ab.TELEGRAM_CALLBACK_HANDLER_PREFIXES)
        self.assertTrue(generated)
        self.assertEqual(generated - registered, set(),
                         f"boutons sans préfixe enregistré : {sorted(generated - registered)}")

    def test_vip_menu_command_reaches_vip_handler(self):
        etat = {"proprio": ["101"]}
        update = {"update_id": 1, "message": {
            "chat": {"id": "101", "type": "private"},
            "from": {"id": 101, "first_name": "Owner"},
            "text": "/vip",
        }}
        with patch.object(ab, "autorise", return_value=True), \
             patch.object(ab, "_envoi_sur") as send:
            ab.traiter(etat, {"101"}, [update])

        send.assert_called_once()
        self.assertIn("100 % GRATUIT", send.call_args.kwargs["text"])

    def test_losing_trades_menu_command_reaches_history_handler(self):
        etat = {"proprio": ["101"]}
        update = {"update_id": 2, "message": {
            "chat": {"id": "101", "type": "private"},
            "from": {"id": 101, "first_name": "Owner"},
            "text": "/perdantes",
        }}
        with patch.object(ab, "autorise", return_value=True), \
             patch.object(ab, "texte_journal", return_value="journal pertes"), \
             patch.object(ab, "boutons_statistiques", return_value="keyboard"), \
             patch.object(ab, "_envoi_sur") as send:
            ab.traiter(etat, {"101"}, [update])

        send.assert_called_once_with("101", text="journal pertes", reply_markup="keyboard")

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

    def test_existing_version_5_users_receive_the_current_keyboard(self):
        # Version 5 predates removal of legacy Mon bot / NASDAQ buttons.
        etat = {"clavier_v": {"chat-test": 5}}
        with patch.object(ab, "TOKEN", "test-token"), patch.object(ab, "_envoi_sur", return_value={"ok": True, "result": {"message_id": 2}}) as send:
            ab.renvoyer_claviers(etat, {"chat-test"}, uniquement_chats=True)

        send.assert_called_once()
        self.assertGreater(ab.CLAVIER_VERSION, 5)
        self.assertEqual(etat["clavier_v"]["chat-test"], ab.CLAVIER_VERSION)
        keyboard = send.call_args.kwargs["reply_markup"]
        self.assertNotIn("Analyse Nasdaq", keyboard)



if __name__ == "__main__":
    unittest.main()
