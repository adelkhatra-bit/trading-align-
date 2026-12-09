"""Telegram integration tests for owner-only ALIGN scalp test controls."""
from __future__ import annotations

import json
import os
import sys
import unittest
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import align_bot as ab
import align_scalp_test


NOW = 1_800_000_000


def rising_bars(count, seconds, now, step=0.08, base=100.0, bullish=True):
    end = int(now // seconds) * seconds - seconds
    bars = []
    for index in range(count):
        close = base + (index * step if bullish else -index * step)
        opened = close - 0.03 if bullish else close + 0.03
        bars.append({
            "t": end - (count - 1 - index) * seconds,
            "o": opened, "h": max(opened, close) + 0.12,
            "l": min(opened, close) - 0.12, "c": close,
            "volume_source": "test fixture",
        })
    return bars


def long_setup():
    m1 = rising_bars(100, 60, NOW, step=0.025, base=100)
    m3 = rising_bars(40, 180, NOW, step=0.02, base=100)
    m5 = rising_bars(40, 300, NOW, step=0.02, base=100)
    closes = [bar["c"] for bar in m1]
    alpha = 2 / 10
    ema = sum(closes[:9]) / 9
    for value in closes[9:]:
        ema = alpha * value + (1 - alpha) * ema
    m1[-1].update(o=ema - 0.02, c=ema + 0.04, l=ema - 0.06, h=ema + 0.08)
    return m1, m3, m5, m1[-1]["c"] + 0.01


def callback(update_id, data, user_id=101):
    return {
        "update_id": update_id,
        "callback_query": {
            "id": "callback-{}".format(update_id),
            "data": data,
            "from": {"id": user_id, "first_name": "Owner"},
            "message": {"chat": {"id": user_id, "type": "private"}},
        },
    }


class ScalpTestTelegramTests(unittest.TestCase):
    def setUp(self):
        ab.TELEGRAM_AUDIT["actions_seen"].clear()

    def test_owner_commentator_markup_exposes_market_scoped_scan_button(self):
        state = {"proprio": ["101"]}
        for market in ("BTC", "GOLD"):
            keyboard = json.loads(ab.markup_analyse(state, market, {}, "101"))
            buttons = [button for row in keyboard["inline_keyboard"] for button in row]
            self.assertTrue(any(button.get("callback_data") == "scalpwatch:{}".format(market) for button in buttons))

    def test_non_owner_commentator_markup_does_not_expose_test_scan(self):
        state = {"proprio": ["101"]}
        keyboard = json.loads(ab.markup_analyse(state, "BTC", {}, "202"))
        buttons = [button for row in keyboard["inline_keyboard"] for button in row]
        self.assertFalse(any(str(button.get("callback_data", "")).startswith("scalpwatch:") for button in buttons))
        self.assertFalse(any(str(button.get("callback_data", "")).startswith("scalpstop:") for button in buttons))

    def test_owner_can_start_only_the_selected_market_scan(self):
        state = {"proprio": ["101"], "chats": ["101"], "BTC": {}, "GOLD": {}}
        with mock.patch.object(ab, "telegram", return_value={"ok": True}), \
             mock.patch.object(ab, "_envoi_sur", return_value={"ok": True}) as send:
            ab.traiter(state, {"101"}, [callback(1, "scalpwatch:BTC")])
        self.assertIn("101", state["scalp_test_watch"]["BTC"])
        self.assertNotIn("GOLD", state["scalp_test_watch"])
        self.assertTrue(any("SCALP TEST ACTIVÉ" in str(call.kwargs.get("text", "")) for call in send.call_args_list))

    def test_non_owner_cannot_start_a_scan(self):
        state = {"proprio": ["101"], "chats": ["202"]}
        with mock.patch.object(ab, "telegram", return_value={"ok": True}), \
             mock.patch.object(ab, "_envoi_sur") as send:
            ab.traiter(state, {"202"}, [callback(2, "scalpwatch:BTC", user_id=202)])
        self.assertNotIn("scalp_test_watch", state)
        self.assertFalse(send.called)

    def test_start_is_refused_when_an_official_align_position_is_open(self):
        state = {"proprio": ["101"], "chats": ["101"], "BTC": {"trade": {"d": 1}}}
        with mock.patch.object(ab, "telegram", return_value={"ok": True}), \
             mock.patch.object(ab, "_envoi_sur") as send:
            ab.traiter(state, {"101"}, [callback(3, "scalpwatch:BTC")])
        self.assertNotIn("scalp_test_watch", state)
        self.assertTrue(any("position ALIGN est déjà ouverte" in str(call.kwargs.get("text", "")) for call in send.call_args_list))

    def test_owner_can_stop_scan_for_one_market_without_stopping_the_other(self):
        state = {
            "proprio": ["101"], "chats": ["101"],
            "scalp_test_watch": {"BTC": {"101": {"last_m1_t": 10}}, "GOLD": {"101": {"last_m1_t": 20}}},
        }
        with mock.patch.object(ab, "telegram", return_value={"ok": True}), \
             mock.patch.object(ab, "_envoi_sur", return_value={"ok": True}):
            ab.traiter(state, {"101"}, [callback(4, "scalpstop:BTC")])
        self.assertNotIn("BTC", state["scalp_test_watch"])
        self.assertIn("GOLD", state["scalp_test_watch"])

    def test_background_scan_cancels_result_if_official_trade_opens_during_market_fetch(self):
        m1, m3, m5, price = long_setup()
        state = {
            "proprio": ["101"],
            "scalp_test_watch": {"BTC": {"101": {"started_t": NOW - 5, "last_m1_t": 0}}},
            "BTC": {},
        }
        def candles(pair, interval):
            if interval == 5:
                state["BTC"]["trade"] = {"d": 1}
            return {1: m1, 3: m3, 5: m5}[interval]
        sent = []
        def send(chat_id, text, reply_markup=None):
            sent.append((chat_id, text, reply_markup))
            return {"ok": True}
        with (
            mock.patch.object(ab, "bougies", side_effect=candles),
            mock.patch.object(ab, "prix_actuel", return_value=price),
            mock.patch.object(ab, "_scalp_test_envoyer_prive", side_effect=send),
        ):
            delivered = ab._cycle_scanner_scalp_test(state, now=NOW)
        self.assertEqual(delivered, 0)
        self.assertEqual(sent, [])
        self.assertIn("trade", state["BTC"])

    def test_background_scan_sends_one_private_test_result_and_creates_no_align_trade(self):
        m1, m3, m5, price = long_setup()
        state = {
            "proprio": ["101"],
            "scalp_test_watch": {"BTC": {"101": {"started_t": NOW - 5, "last_m1_t": 0}}},
            "BTC": {},
        }
        def candles(pair, interval):
            return {1: m1, 3: m3, 5: m5}[interval]
        sent = []
        def send(chat_id, text, reply_markup=None):
            sent.append((chat_id, text, reply_markup))
            return {"ok": True}
        with mock.patch.object(ab, "bougies", side_effect=candles), \
             mock.patch.object(ab, "prix_actuel", return_value=price), \
             mock.patch.object(ab, "_scalp_test_envoyer_prive", side_effect=send):
            delivered = ab._cycle_scanner_scalp_test(state, now=NOW)
        self.assertEqual(delivered, 1)
        self.assertEqual(sent[0][0], "101")
        self.assertIn("SCALP TEST", sent[0][1])
        self.assertIn("Entry TEST", sent[0][1])
        self.assertIn("hors signal officiel Pine v25", sent[0][1])
        self.assertFalse((state.get("BTC") or {}).get("trade"))
        self.assertNotIn("BTC", state["scalp_test_watch"])


if __name__ == "__main__":
    unittest.main()
