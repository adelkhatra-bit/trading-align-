#!/usr/bin/env python3
"""Optional Playwright browser. Dedicated profile and explicit HTTPS host allowlist.

Only reads pages, follows allowlisted links, and fills fields. Never submits forms.
"""
from __future__ import annotations

import argparse
import os
from pathlib import Path
from urllib.parse import urlparse


def allowed_hosts() -> set[str]:
    return {host.strip().lower() for host in os.getenv("JARVIS_BROWSER_ALLOWLIST", "").split(",")
            if host.strip()}


def validate_url(url: str) -> str:
    parsed = urlparse(url)
    if parsed.scheme != "https" or not parsed.hostname:
        raise ValueError("Only HTTPS URLs are allowed")
    host = parsed.hostname.lower()
    allowed = allowed_hosts()
    if not allowed or not any(host == item or host.endswith("." + item) for item in allowed):
        raise PermissionError(f"Domain not allowed: {host}. Configure JARVIS_BROWSER_ALLOWLIST.")
    return url


def browser_action(action: str, url: str, text: str | None = None) -> str:
    try:
        from playwright.sync_api import sync_playwright
    except ImportError as exc:
        raise RuntimeError("Install browser extras: pip install -r jarvis/requirements.txt; then playwright install chromium") from exc
    target = validate_url(url)
    profile = Path(os.getenv("JARVIS_BROWSER_PROFILE", "jarvis-data/browser-profile")).resolve()
    profile.mkdir(parents=True, exist_ok=True)
    with sync_playwright() as p:
        context = p.chromium.launch_persistent_context(str(profile), headless=True)
        try:
            page = context.pages[0] if context.pages else context.new_page()
            page.goto(target, wait_until="domcontentloaded", timeout=30000)
            validate_url(page.url)
            if action == "read":
                return (page.title() + "\n" + page.locator("body").inner_text(timeout=10000))[:16000]
            if action == "click":
                if not text:
                    raise ValueError("Provide visible link text")
                page.get_by_role("link", name=text, exact=True).first.click(timeout=10000)
                validate_url(page.url)
                return "Followed an allowlisted link. No form submission was initiated."
            if action == "fill":
                if not text or "||" not in text:
                    raise ValueError("Fill format: CSS_SELECTOR||VALUE")
                selector, value = text.split("||", 1)
                page.locator(selector).fill(value, timeout=10000)
                return "Field filled. Form was not submitted."
            raise ValueError("Action must be read, click, or fill")
        finally:
            context.close()


def main() -> int:
    parser = argparse.ArgumentParser(description="JARVIS isolated browser")
    parser.add_argument("action", choices=["read", "click", "fill"])
    parser.add_argument("url")
    parser.add_argument("--text")
    args = parser.parse_args()
    print(browser_action(args.action, args.url, args.text))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
