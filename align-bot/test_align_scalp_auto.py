"""Automatic ALIGN M1/M3/M5 scalping routing regression tests."""
from __future__ import annotations

import os
import sys
import unittest
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import align_bot as ab


NOW = 1_800_000_000


def closed_m1(now=NOW, opened=None):
    opened = int(now // 60) * 60 - 60 if opened is None else int(opened)
    return [{
        "t": opened, "o": 100.0, "h": 101.0, "l": 99.0, "c": 100.5,
        "volume_source": "test fixture",
    }]


def valid_setup(trigger_time=NOW - 60, direction=1):
    return {
        "valid": True,
        "direction": direction,
        "direction_label": "LONG" if direction == 1 else "SHORT",
        "entry": 100.5,
        "sl": 99.5 if direction == 1 else 101.5,
        "tp1": 102.5 if direction == 1 else 98.5,
        "tp2": 103.5 if direction == 1 else 97.5,
        "trigger_time": trigger_time,
        "timeframe_directions": {"M1": direction, "M3": direction, "M5": direction},
        "source_labels": {
            "BTC": "Kraken XBTUSD OHLC + ticker spot",
            "GOLD": "Kraken PAXGUSD + spot XAU/USD",
        },
    }


class AutomaticScalpScannerTests(unittest.TestCase):
    def setUp(self):
        while not ab.FAST_LAYER_EVENTS.empty():
            try:
                ab.FAST_LAYER_EVENTS.get_nowait()
            except Exception:
                break
        ab.SCALP_AUTO_LAST_ERROR.clear()
        with ab.SCALP_AUTO_QUEUE_LOCK:
            ab.SCALP_AUTO_QUEUED.clear()

    def tearDown(self):
        while not ab.FAST_LAYER_EVENTS.empty():
            try:
                ab.FAST_LAYER_EVENTS.get_nowait()
            except Exception:
                break

    def _market_data(self, latest_m1=None):
        m1 = closed_m1(NOW, latest_m1)
        m5 = [{"t": NOW - 300, "o": 100.0, "h": 101.0, "l": 99.0, "c": 100.5}]
        def candles(pair, interval):
            return m1 if interval == 1 else m5
        return candles, m1, m5

    def test_scans_btc_and_gold_automatically_without_manual_watch(self):
        candles, _, _ = self._market_data()
        state = {"BTC": {}, "GOLD": {}}
        scanner_result = valid_setup()

        with mock.patch.object(ab, "bougies", side_effect=candles), \
             mock.patch.object(ab, "regrouper", return_value=closed_m1()), \
             mock.patch.object(ab, "prix_actuel", return_value=100.5), \
             mock.patch.object(ab, "cme_ouvert", return_value=True), \
             mock.patch.object(ab.align_scalp_test, "scan_scalping_setup", return_value=scanner_result) as scan:
            queued = ab._cycle_scanner_scalp_auto(state, now=NOW)

        self.assertEqual(queued, 2)
        self.assertEqual(scan.call_count, 2)
        self.assertNotIn("scalp_test_watch", state)  # aucun clic propriétaire requis
        events = [ab.FAST_LAYER_EVENTS.get_nowait(), ab.FAST_LAYER_EVENTS.get_nowait()]
        self.assertEqual({event["market"] for event in events}, {"BTC", "GOLD"})
        self.assertTrue(all(event["state"] == "SCALP_READY" for event in events))
        self.assertTrue(all(event["signal_key"] for event in events))

    def test_new_signal_is_not_repeated_for_the_same_closed_m1_candle(self):
        candles, _, _ = self._market_data()
        state = {"BTC": {}, "GOLD": {}}
        scanner_result = valid_setup()

        with mock.patch.object(ab, "bougies", side_effect=candles), \
             mock.patch.object(ab, "regrouper", return_value=closed_m1()), \
             mock.patch.object(ab, "prix_actuel", return_value=100.5), \
             mock.patch.object(ab, "cme_ouvert", return_value=True), \
             mock.patch.object(ab.align_scalp_test, "scan_scalping_setup", return_value=scanner_result) as scan:
            first = ab._cycle_scanner_scalp_auto(state, now=NOW)
            second = ab._cycle_scanner_scalp_auto(state, now=NOW + 5)

        self.assertEqual(first, 2)
        self.assertEqual(second, 0)
        self.assertEqual(scan.call_count, 2)  # une analyse par marché, pas à chaque boucle de 10 s
        self.assertEqual(ab.FAST_LAYER_EVENTS.qsize(), 2)

    def test_open_official_position_blocks_automatic_scalp_for_that_market(self):
        candles, _, _ = self._market_data()
        state = {"BTC": {"trade": {"d": 1}}, "GOLD": {}}

        with mock.patch.object(ab, "bougies", side_effect=candles), \
             mock.patch.object(ab, "regrouper", return_value=closed_m1()), \
             mock.patch.object(ab, "prix_actuel", return_value=100.5), \
             mock.patch.object(ab, "cme_ouvert", return_value=True), \
             mock.patch.object(ab.align_scalp_test, "scan_scalping_setup", return_value=valid_setup()) as scan:
            queued = ab._cycle_scanner_scalp_auto(state, now=NOW)

        self.assertEqual(queued, 1)
        self.assertEqual(scan.call_count, 1)
        event = ab.FAST_LAYER_EVENTS.get_nowait()
        self.assertEqual(event["market"], "GOLD")
        self.assertTrue(ab.FAST_LAYER_EVENTS.empty())

    def test_same_m1_trigger_is_not_reannounced_on_a_later_m1_close(self):
        candles, _, _ = self._market_data()
        state = {"BTC": {}, "GOLD": {}}
        scanner_result = valid_setup(trigger_time=NOW - 60)
        call_count = {"n": 0}
        def next_setup(*args, **kwargs):
            call_count["n"] += 1
            return scanner_result

        with mock.patch.object(ab, "bougies", side_effect=candles), \
             mock.patch.object(ab, "regrouper", return_value=closed_m1()), \
             mock.patch.object(ab, "prix_actuel", return_value=100.5), \
             mock.patch.object(ab, "cme_ouvert", return_value=True), \
             mock.patch.object(ab.align_scalp_test, "scan_scalping_setup", side_effect=next_setup):
            first = ab._cycle_scanner_scalp_auto(state, now=NOW)
            routed = []
            self.assertEqual(ab.ajouter_evenements_fast(state, routed), 2)
            # Advance the source M1 candle while the scanner still sees the same retest trigger.
            later_m1 = closed_m1(NOW + 60)
            with mock.patch.object(ab, "bougies", side_effect=lambda pair, interval: later_m1 if interval == 1 else self._market_data()[2]):
                second = ab._cycle_scanner_scalp_auto(state, now=NOW + 60)

        self.assertEqual(first, 2)
        self.assertEqual(second, 0)  # same trigger key + cooldown
        self.assertEqual(call_count["n"], 4)

    def test_persisted_pending_signal_is_requeued_after_a_worker_restart(self):
        event = {
            "market": "BTC",
            "state": "SCALP_READY",
            "signal_key": "LONG:1799999940",
            "fr": ab._texte_scalp_auto("BTC", valid_setup(), anglais=False),
            "en": ab._texte_scalp_auto("BTC", valid_setup(), anglais=True),
        }
        state = {
            "BTC": {},
            "GOLD": {"trade": {"d": -1}},  # isolate the retry to BTC
            "scalp_auto": {"BTC": {"pending_signal": event}},
        }
        with ab.SCALP_AUTO_QUEUE_LOCK:
            ab.SCALP_AUTO_QUEUED.clear()  # a new worker has an empty in-memory queue
        queued = ab._cycle_scanner_scalp_auto(state, now=NOW)
        self.assertEqual(queued, 1)
        self.assertEqual(ab.FAST_LAYER_EVENTS.get_nowait(), event)
        self.assertTrue(ab.FAST_LAYER_EVENTS.empty())
        self.assertEqual(state["scalp_auto"]["BTC"]["pending_signal"], event)

    def test_scalp_signal_is_explicitly_independent_and_routes_only_to_its_market_channel(self):
        event = {
            "market": "BTC",
            "state": "SCALP_READY",
            "signal_key": "LONG:1799999940",
            "fr": ab._texte_scalp_auto("BTC", valid_setup(), anglais=False),
            "en": ab._texte_scalp_auto("BTC", valid_setup(), anglais=True),
        }
        item = ab._evenement_fast_vers_telegram({}, event)
        self.assertIsNotNone(item)
        self.assertEqual(item[0], {"BTC"})
        self.assertFalse(item[4])  # entry levels use the normal scoped signal route, not FAST pre-alert permission
        fr = "\n".join(item[1])
        en = "\n".join(item[2])
        self.assertTrue(ab.est_entree(fr))
        self.assertTrue(ab.contient_niveaux(fr))
        self.assertIn("SIGNAL SCALP CONFIRMÉ", fr)
        self.assertIn("Hors plan Pine M15", fr)
        self.assertIn("SCALP SIGNAL CONFIRMED", en)
        self.assertIn("Separate from Pine M15", en)
        self.assertNotIn("AUTOMATIQUE", fr)
        self.assertNotIn("AUTOMATIC", en)

        message = ab.Msg(fr)
        message.marches = frozenset(item[0])
        state = {"canaux_marche": {"BTC": "-100123", "GOLD": "-100456"}}
        self.assertEqual(ab.destinataires_message(state, set(), message), ["-100123"])

    def test_scalp_message_puts_entry_stop_and_targets_in_first_four_lines(self):
        fr = ab._texte_scalp_auto("GOLD", valid_setup(direction=-1), anglais=False)
        en = ab._texte_scalp_auto("GOLD", valid_setup(direction=-1), anglais=True)
        self.assertEqual(len(fr), 6)
        self.assertEqual(len(en), 6)
        self.assertIn("🔴 GOLD - SHORT", fr[0])
        self.assertIn("ENTRÉE INDICATIVE", fr[1])
        self.assertIn("STOP-LOSS", fr[2])
        self.assertIn("TP1", fr[3])
        self.assertIn("TP2", fr[3])
        self.assertIn("SIGNAL SCALP CONFIRMÉ", fr[4])
        self.assertIn("aucun ordre broker envoyé", fr[5].lower())
        self.assertIn("ENTRY INDICATIVE", en[1])
        self.assertIn("STOP-LOSS", en[2])
        self.assertIn("TP1", en[3])
        self.assertIn("TP2", en[3])
        self.assertIn("SCALP SIGNAL CONFIRMED", en[4])
        self.assertIn("No broker order sent", en[5])
        self.assertNotIn("AUTOMATIQUE", "\n".join(fr))
        self.assertNotIn("AUTOMATIC", "\n".join(en))

    def test_scalp_signal_gets_full_text_and_savoir_plus_and_position_buttons(self):
        state = {"canaux_marche": {"GOLD": "-100456"}}
        event = {
            "market": "GOLD",
            "state": "SCALP_READY",
            "signal_key": "SHORT:1799999940",
            "fr": ab._texte_scalp_auto("GOLD", valid_setup(direction=-1), anglais=False),
            "en": ab._texte_scalp_auto("GOLD", valid_setup(direction=-1), anglais=True),
        }
        item = ab._evenement_fast_vers_telegram(state, event)
        self.assertFalse(item[4])  # entry signal, not a FAST pre-alert
        self.assertTrue(item[5])   # dedicated full-message routing
        expected = "\n".join(item[1])
        with mock.patch.object(ab, "destinataires_message", return_value=["-100456"]), \
             mock.patch.object(ab, "_envoi_sur", return_value={"ok": True}) as send:
            ab.diffuser_evenements(state, set(), [item])
        send.assert_called_once()
        kwargs = send.call_args.kwargs
        self.assertEqual(kwargs["text"], expected)
        keyboard = __import__("json").loads(kwargs["reply_markup"])
        labels = [button["text"] for row in keyboard["inline_keyboard"] for button in row]
        self.assertIn("🧠 Savoir plus GOLD", labels)
        self.assertIn("📍 Je prends cette position", labels)
        self.assertIn("🙅 Pas rentré cette fois", labels)
        self.assertTrue(keyboard["inline_keyboard"][0][0]["url"].endswith("?start=ecran_gold"))

    def test_scalp_auto_message_is_not_counted_as_an_official_pine_plan(self):
        message = "\n".join(ab._texte_scalp_auto("BTC", valid_setup(), anglais=False))
        before = ab.TELEGRAM_AUDIT["signal_plans_sent"]
        with (
            mock.patch.object(ab, "_telegram_sortant_autorise", return_value=True),
            mock.patch.object(ab, "_telegram_verifie_cooldown"),
            mock.patch.object(ab, "http_json", return_value={"ok": True, "result": {"message_id": 987}}),
        ):
            result = ab.telegram(
                "sendMessage", chat_id="-100123", text=message, reply_markup="{}"
            )
        self.assertTrue(result["ok"])
        self.assertEqual(ab.TELEGRAM_AUDIT["signal_plans_sent"], before)

    def test_scalp_event_routing_is_market_scoped_and_deduplicated(self):
        event = {
            "market": "GOLD",
            "state": "SCALP_READY",
            "signal_key": "SHORT:1799999940",
            "fr": ab._texte_scalp_auto("GOLD", valid_setup(direction=-1), anglais=False),
            "en": ab._texte_scalp_auto("GOLD", valid_setup(direction=-1), anglais=True),
        }
        state = {"GOLD": {}, "scalp_auto": {"GOLD": {}}}
        ab.FAST_LAYER_EVENTS.put(event)
        first = []
        self.assertEqual(ab.ajouter_evenements_fast(state, first), 1)
        self.assertEqual(first[0][0], {"GOLD"})
        self.assertEqual(state["scalp_auto"]["GOLD"]["routed_signal_key"], event["signal_key"])

        ab.FAST_LAYER_EVENTS.put(event)
        second = []
        self.assertEqual(ab.ajouter_evenements_fast(state, second), 0)
        self.assertEqual(second, [])

    def test_scalp_signal_is_rejected_if_an_official_trade_opens_before_routing(self):
        event = {
            "market": "BTC",
            "state": "SCALP_READY",
            "signal_key": "LONG:1799999940",
            "fr": ab._texte_scalp_auto("BTC", valid_setup(), anglais=False),
            "en": ab._texte_scalp_auto("BTC", valid_setup(), anglais=True),
        }
        state = {"BTC": {"trade": {"d": 1}}, "scalp_auto": {"BTC": {}}}
        ab.FAST_LAYER_EVENTS.put(event)
        events = []
        self.assertEqual(ab.ajouter_evenements_fast(state, events), 0)
        self.assertEqual(events, [])


if __name__ == "__main__":
    unittest.main()
