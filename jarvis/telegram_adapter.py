#!/usr/bin/env python3
"""Opt-in Telegram interface for local JARVIS.

Uses a dedicated Telegram bot token from the local environment and an explicit
numeric user-ID allowlist. It cannot access personal account history or ALIGN bot.
"""
from __future__ import annotations

import json
import os
import time
import urllib.error
import urllib.parse
import urllib.request

from runtime import ask, remember

API_ROOT = "https://api.telegram.org/bot"


def allowed_ids() -> set[int]:
    raw = os.getenv("JARVIS_TELEGRAM_ALLOWED_USER_IDS", "")
    try:
        return {int(item.strip()) for item in raw.split(",") if item.strip()}
    except ValueError as exc:
        raise RuntimeError("Telegram allowlist must contain numeric user IDs only") from exc


def telegram_call(token: str, method: str, payload: dict | None = None) -> dict:
    data = json.dumps(payload or {}).encode()
    request = urllib.request.Request(
        f"{API_ROOT}{token}/{method}", data=data,
        headers={"Content-Type": "application/json"},
    )
    with urllib.request.urlopen(request, timeout=40) as response:
        result = json.loads(response.read().decode())
    if not result.get("ok"):
        raise RuntimeError(f"Telegram API error in {method}")
    return result


def send_message(token: str, chat_id: int, text: str) -> None:
    telegram_call(token, "sendMessage", {
        "chat_id": chat_id, "text": text[:4000], "disable_web_page_preview": True
    })


def handle_update(token: str, update: dict, permitted: set[int]) -> None:
    message = update.get("message") or update.get("edited_message")
    if not message or not isinstance(message.get("text"), str):
        return
    sender = (message.get("from") or {}).get("id")
    chat_id = (message.get("chat") or {}).get("id")
    if not isinstance(sender, int) or sender not in permitted or not isinstance(chat_id, int):
        return
    text = message["text"].strip()
    if text == "/start":
        send_message(token, chat_id, "JARVIS local est connecté. Commandes : /ask, /remember, /help.")
    elif text == "/help":
        send_message(token, chat_id, "/ask votre question — interroger le modèle local\n/remember un fait — enregistrer une mémoire locale")
    elif text.startswith("/remember "):
        remember(text[len("/remember "):], "telegram")
        send_message(token, chat_id, "Mémoire locale enregistrée.")
    elif text.startswith("/ask "):
        try:
            send_message(token, chat_id, ask(text[len("/ask "):]))
        except Exception as exc:
            send_message(token, chat_id, f"Erreur JARVIS : {str(exc)[:500]}")
    else:
        send_message(token, chat_id, "Utilise /ask, /remember ou /help.")


def run() -> None:
    token = os.getenv("JARVIS_TELEGRAM_TOKEN", "").strip()
    permitted = allowed_ids()
    if not token or not permitted:
        raise RuntimeError("Set JARVIS_TELEGRAM_TOKEN and JARVIS_TELEGRAM_ALLOWED_USER_IDS locally.")
    offset = None
    print("JARVIS Telegram adapter started. Ctrl+C to stop.")
    while True:
        try:
            payload = {"timeout": 25, "allowed_updates": ["message"]}
            if offset is not None:
                payload["offset"] = offset
            updates = telegram_call(token, "getUpdates", payload).get("result", [])
            for update in updates:
                offset = max(offset or 0, int(update["update_id"]) + 1)
                handle_update(token, update, permitted)
        except KeyboardInterrupt:
            break
        except (urllib.error.URLError, TimeoutError, RuntimeError) as exc:
            print(f"Telegram adapter temporarily unavailable: {exc}")
            time.sleep(5)


if __name__ == "__main__":
    run()
