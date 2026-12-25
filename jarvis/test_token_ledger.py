import tempfile
import unittest
from datetime import datetime, timezone
from pathlib import Path

from token_ledger import daily_report, normalize_usage, record_usage


class TokenLedgerTests(unittest.TestCase):
    def test_openai_usage_and_cached_tokens(self):
        self.assertEqual(
            normalize_usage({
                "prompt_tokens": 100,
                "completion_tokens": 40,
                "total_tokens": 140,
                "prompt_tokens_details": {"cached_tokens": 25},
            }),
            (100, 40, 25, 140),
        )

    def test_anthropic_usage(self):
        self.assertEqual(
            normalize_usage({
                "input_tokens": 70,
                "output_tokens": 30,
                "cache_read_input_tokens": 20,
            }),
            (70, 30, 20, 100),
        )

    def test_daily_report_groups_provider_and_model(self):
        with tempfile.TemporaryDirectory() as folder:
            db = Path(folder) / "usage.sqlite"
            stamp = datetime(2026, 12, 25, 12, tzinfo=timezone.utc)
            record_usage(db, "ollama", "gemma4:e2b",
                         {"input_tokens": 120, "output_tokens": 80}, stamp)
            record_usage(db, "ollama", "gemma4:e2b",
                         {"input_tokens": 10, "output_tokens": 5}, stamp)
            report = daily_report(db, "2026-12-25")
            self.assertEqual(report["totals"]["calls"], 2)
            self.assertEqual(report["totals"]["total_tokens"], 215)
            self.assertEqual(report["providers"][0]["output_tokens"], 85)

    def test_rejects_negative_counts(self):
        with self.assertRaises(ValueError):
            normalize_usage({"input_tokens": -1, "output_tokens": 0})

    def test_does_not_store_prompt_content(self):
        with tempfile.TemporaryDirectory() as folder:
            db = Path(folder) / "usage.sqlite"
            record_usage(db, "test", "model", {
                "input_tokens": 1, "output_tokens": 1,
                "prompt": "must never be persisted",
            })
            report = daily_report(db)
            self.assertNotIn("prompt", str(report))


if __name__ == "__main__":
    unittest.main()
