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
        text = "🟢 BTC - LONG\\nJ'ENTRE MAINTENANT\\nEntry: 100\\nSL: 99\\nTP1: 102\\nTP2: 103"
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
        labels = {button["text"] for button in buttons}
        self.assertIn("🏆 Gagnantes", labels)
        self.assertIn("❌ Perdantes", labels)
        self.assertIn("🧑‍🏫 Mon coach (gratuit)", labels)


if __name__ == "__main__":
    unittest.main()
