import unittest
from unittest.mock import patch

import telegram_adapter


class TelegramAdapterTests(unittest.TestCase):
    def test_rejects_non_numeric_allowlist(self):
        with patch.dict("os.environ", {"JARVIS_TELEGRAM_ALLOWED_USER_IDS": "abc"}):
            with self.assertRaises(RuntimeError):
                telegram_adapter.allowed_ids()

    def test_ignores_unauthorized_sender(self):
        with patch.object(telegram_adapter, "send_message") as send, \
             patch.object(telegram_adapter, "ask") as ask:
            telegram_adapter.handle_update("not-a-real-token", {
                "message": {
                    "from": {"id": 999},
                    "chat": {"id": 999},
                    "text": "/ask hello"
                }
            }, {123})
            send.assert_not_called()
            ask.assert_not_called()

    def test_authorized_sender_can_query_local_model(self):
        with patch.object(telegram_adapter, "ask", return_value="local answer") as ask, \
             patch.object(telegram_adapter, "send_message") as send:
            telegram_adapter.handle_update("token-from-env", {
                "message": {
                    "from": {"id": 123},
                    "chat": {"id": 456},
                    "text": "/ask hello"
                }
            }, {123})
            ask.assert_called_once_with("hello")
            send.assert_called_once_with("token-from-env", 456, "local answer")


if __name__ == "__main__":
    unittest.main()
