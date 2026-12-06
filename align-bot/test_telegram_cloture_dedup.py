"""Regression tests for duplicate Telegram candle-close cards."""
import unittest
from unittest.mock import patch

import align_bot as ab


WAIT_CARD = (
    "📍 BTC - ATTENTE\n"
    "🔴 PAS D'ENTRÉE — SIGNAL NON CONFIRMÉ\n"
    "⏳ Raison : Hors zone\n"
    "🚀 Déclencheur : Clôture 5 min"
)
READY_CARD = (
    "📍 BTC - LONG\n"
    "🟢 SIGNAL VALIDÉ — VÉRIFIE LES NIVEAUX\n"
    "⏳ Raison : Confirmation\n"
    "🚀 Déclencheur : Clôture 5 min"
)


class TelegramCandleCloseDedupTests(unittest.TestCase):
    def _state(self):
        return {
            "veille_cloture": {
                "BTC": {
                    "42": {"tf": "5m", "dernier_t": 300, "restants": 3}
                }
            }
        }

    def _run(self, state, r, text_side_effect):
        with (
            patch.object(ab, "marche_autorise", return_value=True),
            patch.object(ab, "coach_actif", return_value=True),
            patch.object(ab, "texte_cloture", side_effect=text_side_effect),
            patch.object(ab, "markup_analyse", return_value=None),
            patch.object(ab, "_telegram_envoyer_veille_cloture", return_value={"ok": True}) as send,
            patch.object(ab.time, "time", return_value=1000),
        ):
            for _ in range(3):
                ab.notifier_clotures(state, "BTC", r, {})
        return send

    def test_same_wait_decision_is_sent_once_across_three_new_candles(self):
        state = self._state()
        r = {"b5": [{"t": 300}, {"t": 600}, {"t": 900}, {"t": 1200}]}

        send = self._run(state, r, [WAIT_CARD, WAIT_CARD, WAIT_CARD])

        self.assertEqual(send.call_count, 1)
        self.assertNotIn("42", state["veille_cloture"]["BTC"])

    def test_changed_decision_is_sent_after_duplicate_wait_cards_are_suppressed(self):
        state = self._state()
        r = {"b5": [{"t": 300}, {"t": 600}, {"t": 900}, {"t": 1200}]}

        send = self._run(state, r, [WAIT_CARD, WAIT_CARD, READY_CARD])

        self.assertEqual(send.call_count, 2)
        self.assertEqual(send.call_args.kwargs["text"], READY_CARD)
        self.assertNotIn("42", state["veille_cloture"]["BTC"])


if __name__ == "__main__":
    unittest.main()
