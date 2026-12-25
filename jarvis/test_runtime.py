import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import browser
import runtime


class RuntimeTests(unittest.TestCase):
    def test_memory_round_trip(self):
        with tempfile.TemporaryDirectory() as folder:
            db = Path(folder) / "jarvis.sqlite"
            runtime.remember("Prefers concise French answers", "preference", db)
            self.assertEqual(runtime.recall(db), ["[preference] Prefers concise French answers"])

    def test_memory_rejects_empty_and_oversized(self):
        with tempfile.TemporaryDirectory() as folder:
            db = Path(folder) / "jarvis.sqlite"
            with self.assertRaises(ValueError):
                runtime.remember("  ", db_path=db)
            with self.assertRaises(ValueError):
                runtime.remember("x" * 2001, db_path=db)

    def test_browser_requires_https(self):
        with self.assertRaises(ValueError):
            browser.validate_url("http://example.com")

    def test_browser_requires_explicit_allowlist(self):
        with patch.dict(os.environ, {"JARVIS_BROWSER_ALLOWLIST": ""}):
            with self.assertRaises(PermissionError):
                browser.validate_url("https://example.com")

    def test_browser_allowlist_matches_exact_domain_and_subdomain(self):
        with patch.dict(os.environ, {"JARVIS_BROWSER_ALLOWLIST": "example.com"}):
            self.assertEqual(browser.validate_url("https://docs.example.com"), "https://docs.example.com")
            with self.assertRaises(PermissionError):
                browser.validate_url("https://notexample.com")


if __name__ == "__main__":
    unittest.main()
