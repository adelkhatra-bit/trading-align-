"""Regression tests for Telegram /start deep-link routing and channel buttons."""
from __future__ import annotations

import json
import os
import sys
import unittest
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import align_bot as ab


class TelegramStartDeepLinkTests(unittest.TestCase):
    def test_markets_deep_link_opens_market_selection(self):
        with mock.patch.object(ab, "menu_marches") as action:
            self.assertTrue(ab._traiter_payload_start_direct({}, "123", "marches"))
        action.assert_called_once_with({}, "123")

    def test_not_entered_deep_link_runs_not_entered_action(self):
        with mock.patch.object(ab, "pas_rentre") as action:
            self.assertTrue(ab._traiter_payload_start_direct({}, "123", "pasrentre"))
        action.assert_called_once_with({}, "123")

    def test_live_presence_deep_link_runs_presence_action(self):
        with mock.patch.object(ab, "live_present") as action:
            self.assertTrue(ab._traiter_payload_start_direct({}, "123", "present"))
        action.assert_called_once_with({}, "123")

    def test_finance_details_deep_link_sends_full_finance_message(self):
        etat = {"finance": "state"}
        with (
            mock.patch.object(ab, "texte_compte_finance", return_value="finance details") as body,
            mock.patch.object(ab, "markup_compte_finance", return_value='{"inline_keyboard": []}') as keyboard,
            mock.patch.object(ab, "_envoi_sur") as send,
        ):
            self.assertTrue(ab._traiter_payload_start_direct(etat, "123", "financeplus"))
        send.assert_called_once_with(
            "123",
            text="finance details",
            reply_markup='{"inline_keyboard": []}',
        )
        body.assert_called_once_with()
        keyboard.assert_called_once_with()

    def test_unknown_payload_falls_through_to_existing_start_command_router(self):
        self.assertFalse(ab._traiter_payload_start_direct({}, "123", "analyse_btc"))
        self.assertIn("/analyse_btc", ab.COMMANDES)
        self.assertIn("/rentre", ab.COMMANDES)

    def test_case_and_whitespace_are_normalized(self):
        with mock.patch.object(ab, "menu_marches") as action:
            self.assertTrue(ab._traiter_payload_start_direct({}, "123", "  MARCHES  "))
        action.assert_called_once_with({}, "123")

    def test_signal_channel_buttons_include_both_position_responses(self):
        text = "🟢 BTC - LONG\nJ'ENTRE MAINTENANT\nEntry: 100\nSL: 99\nTP1: 102\nTP2: 103"
        markup = json.loads(ab.boutons_canal({}, text))
        buttons = [button for row in markup["inline_keyboard"] for button in row]
        by_label = {button["text"]: button for button in buttons}
        self.assertIn("📍 Je prends cette position", by_label)
        self.assertIn("🙅 Pas rentré cette fois", by_label)
        self.assertTrue(by_label["📍 Je prends cette position"]["url"].endswith("?start=rentre"))
        self.assertTrue(by_label["🙅 Pas rentré cette fois"]["url"].endswith("?start=pasrentre"))

    def test_quick_menu_keeps_live_and_market_navigation_visible(self):
        etat = {"BTC": {"trade": {"qui": {"123": {}}}}}
        with mock.patch.object(ab, "live_actif", return_value=True):
            markup = json.loads(ab.boutons_menu_rapide(etat))
        buttons = [button for row in markup["inline_keyboard"] for button in row]
        urls = [button.get("url", "") for button in buttons]
        self.assertTrue(any(url.endswith("?start=present") for url in urls))
        self.assertTrue(any(url.endswith("?start=live") for url in urls))
        self.assertTrue(any(url.endswith("?start=rentre") for url in urls))
        self.assertTrue(any(url.endswith("?start=pasrentre") for url in urls))
        labels = {button["text"] for button in buttons}
        self.assertIn("🏆 Statistiques", labels)
        self.assertIn(ab.bouton_compte_finance(), labels)
        self.assertIn("🤖 Le bot ALIGN", labels)
        self.assertIn("✅ Je suis rentré", labels)
        self.assertIn("🙅 Pas rentré", labels)

    def test_market_selector_displays_all_market_toggles_and_confirmation(self):
        state = {"coach_pending": ["123"]}
        with mock.patch.object(ab, "_envoi_sur") as send:
            ab.menu_marches(state, "123")
        send.assert_called_once()
        keyboard = json.loads(send.call_args.kwargs["reply_markup"])
        buttons = [button for row in keyboard["inline_keyboard"] for button in row]
        labels = {button["text"] for button in buttons}
        callback_data = {button.get("callback_data") for button in buttons}
        self.assertEqual(len([value for value in callback_data if value and value.startswith("markets:")]), len(ab.MARCHES) + 2)
        self.assertIn("markets:ALL", callback_data)
        self.assertIn("markets:OK", callback_data)
        for market in ab.MARCHES:
            self.assertTrue(any(value == f"markets:{market}" for value in callback_data))

    def test_vip_pinned_menu_displays_expected_navigation_buttons(self):
        state = {"canal": "@align_vip_test", "bot": "align_mtf_adel_bot"}
        calls = []
        def send_menu(state_arg, method, chat_id, **kwargs):
            calls.append((method, chat_id, kwargs))
            return {"ok": True, "result": {"message_id": 321}}
        with (
            mock.patch.object(ab, "telegram", return_value={"ok": True, "result": {}}),
            mock.patch.object(ab, "_telegram_menu_canal", side_effect=send_menu),
        ):
            ab.menu_canal_vip(state)
        send_call = next(call for call in calls if call[0] == "sendMessage")
        keyboard = json.loads(send_call[2]["reply_markup"])
        buttons = [button for row in keyboard["inline_keyboard"] for button in row]
        labels = {button["text"] for button in buttons}
        urls = [button.get("url", "") for button in buttons]
        self.assertIn("🥇 Analyse Gold", labels)
        self.assertIn("🟠 Analyse BTC", labels)
        self.assertIn("📡 Mes marchés", labels)
        self.assertIn("📈 Mes résultats", labels)
        self.assertIn("🏆 Gagnantes", labels)
        self.assertIn("❌ Perdantes", labels)
        self.assertTrue(any(url.endswith("?start=marches") for url in urls))
        self.assertTrue(any(url.endswith("?start=analyse_gold") for url in urls))
        self.assertTrue(any(url.endswith("?start=analyse_btc") for url in urls))
        self.assertTrue(any(call[0] == "pinChatMessage" for call in calls))

    def test_finance_menu_shows_the_en_savoir_plus_link(self):
        keyboard = json.loads(ab.markup_compte_finance())
        buttons = [button for row in keyboard["inline_keyboard"] for button in row]
        more = next(button for button in buttons if button["text"] == "📖 En savoir plus")
        self.assertTrue(more["url"].endswith("?start=financeplus"))
        self.assertEqual(len(buttons), 2 + bool(ab.FTMO_LIEN) + 1)

    def test_every_static_bot_deep_link_has_a_dispatch_route(self):
        from pathlib import Path
        import re
        source = (Path(__file__).resolve().parent / "align_bot.py").read_text(encoding="utf-8")
        payloads = set(re.findall(r"\?start=([a-zA-Z0-9_]+)", source))
        command_block = re.search(r"COMMANDES\s*=\s*\{([\s\S]*?)\n\s*\}", source)
        self.assertIsNotNone(command_block)
        commands = set(re.findall(r"""["']/([^"']+)["']\s*:""", command_block.group(1)))
        direct = {"topstep", "marches", "pasrentre", "present", "financeplus"}
        prefixes = ("auto_", "ecran_")
        missing = sorted(payload for payload in payloads
                         if payload not in commands and payload not in direct
                         and not payload.startswith(prefixes))
        self.assertEqual(missing, [])

    def test_btc_and_gold_market_channels_get_navigation_keyboard(self):
        state = {"canaux_marche": {"BTC": "-1001", "GOLD": "-1002"}}
        markup = json.loads(ab.boutons_auto_chaine(state, "-1001"))
        buttons = [button for row in markup["inline_keyboard"] for button in row]
        labels = {button["text"] for button in buttons}
        urls = [button.get("url", "") for button in buttons]
        self.assertIn("🏆 Statistiques", labels)
        self.assertIn(ab.bouton_compte_finance(), labels)
        self.assertIn("🤖 Le bot ALIGN", labels)
        self.assertTrue(any(url.endswith("?start=stats") for url in urls))
        self.assertTrue(any(url.endswith("?start=live") for url in urls))


if __name__ == "__main__":
    unittest.main()
