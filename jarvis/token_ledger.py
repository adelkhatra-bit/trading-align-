#!/usr/bin/env python3
"""Local, privacy-preserving token usage ledger for JARVIS.

Stores only provider/model counters and timestamps. Never stores prompts,
responses, API keys, cookies, or personal browser data.
"""
from __future__ import annotations

import argparse
import json
import sqlite3
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


def _nonnegative_int(value: Any, field: str) -> int:
    try:
        number = int(value or 0)
    except (TypeError, ValueError) as exc:
        raise ValueError(f"{field} must be a non-negative integer") from exc
    if number < 0:
        raise ValueError(f"{field} must be a non-negative integer")
    return number


def normalize_usage(usage: dict[str, Any]) -> tuple[int, int, int, int]:
    """Return input, output, cached-input, total tokens from common API schemas."""
    if not isinstance(usage, dict):
        raise ValueError("usage must be an object")
    input_tokens = usage.get("input_tokens", usage.get("prompt_tokens", 0))
    output_tokens = usage.get("output_tokens", usage.get("completion_tokens", 0))
    cached_tokens = usage.get("cache_read_input_tokens", 0)
    details = usage.get("prompt_tokens_details") or usage.get("input_tokens_details") or {}
    if isinstance(details, dict):
        cached_tokens = max(
            _nonnegative_int(cached_tokens, "cached_input_tokens"),
            _nonnegative_int(details.get("cached_tokens", 0), "cached_input_tokens"),
        )
    input_n = _nonnegative_int(input_tokens, "input_tokens")
    output_n = _nonnegative_int(output_tokens, "output_tokens")
    cached_n = min(input_n, _nonnegative_int(cached_tokens, "cached_input_tokens"))
    total_n = _nonnegative_int(usage.get("total_tokens", input_n + output_n), "total_tokens")
    if total_n < input_n + output_n:
        total_n = input_n + output_n
    return input_n, output_n, cached_n, total_n


def _connect(db_path: str | Path) -> sqlite3.Connection:
    path = Path(db_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(path)
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS token_usage (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            occurred_at TEXT NOT NULL,
            day_utc TEXT NOT NULL,
            provider TEXT NOT NULL,
            model TEXT NOT NULL,
            input_tokens INTEGER NOT NULL CHECK(input_tokens >= 0),
            output_tokens INTEGER NOT NULL CHECK(output_tokens >= 0),
            cached_input_tokens INTEGER NOT NULL CHECK(cached_input_tokens >= 0),
            total_tokens INTEGER NOT NULL CHECK(total_tokens >= 0)
        )
        """
    )
    conn.execute(
        "CREATE INDEX IF NOT EXISTS idx_token_usage_day ON token_usage(day_utc)"
    )
    return conn


def record_usage(
    db_path: str | Path,
    provider: str,
    model: str,
    usage: dict[str, Any],
    occurred_at: datetime | None = None,
) -> dict[str, int]:
    provider, model = provider.strip(), model.strip()
    if not provider or not model:
        raise ValueError("provider and model are required")
    timestamp = occurred_at or datetime.now(timezone.utc)
    if timestamp.tzinfo is None:
        timestamp = timestamp.replace(tzinfo=timezone.utc)
    timestamp = timestamp.astimezone(timezone.utc)
    counts = normalize_usage(usage)
    with _connect(db_path) as conn:
        conn.execute(
            """INSERT INTO token_usage
            (occurred_at, day_utc, provider, model, input_tokens, output_tokens,
             cached_input_tokens, total_tokens)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
            (timestamp.isoformat(), timestamp.date().isoformat(), provider, model, *counts),
        )
    return dict(zip(("input_tokens", "output_tokens", "cached_input_tokens", "total_tokens"), counts))


def daily_report(db_path: str | Path, day_utc: str | None = None) -> dict[str, Any]:
    day = day_utc or datetime.now(timezone.utc).date().isoformat()
    with _connect(db_path) as conn:
        rows = conn.execute(
            """SELECT provider, model, COUNT(*), SUM(input_tokens), SUM(output_tokens),
                      SUM(cached_input_tokens), SUM(total_tokens)
               FROM token_usage WHERE day_utc = ?
               GROUP BY provider, model ORDER BY SUM(total_tokens) DESC""",
            (day,),
        ).fetchall()
    providers = [
        {
            "provider": row[0],
            "model": row[1],
            "calls": row[2],
            "input_tokens": row[3] or 0,
            "output_tokens": row[4] or 0,
            "cached_input_tokens": row[5] or 0,
            "total_tokens": row[6] or 0,
        }
        for row in rows
    ]
    return {
        "day_utc": day,
        "providers": providers,
        "totals": {
            "calls": sum(item["calls"] for item in providers),
            "input_tokens": sum(item["input_tokens"] for item in providers),
            "output_tokens": sum(item["output_tokens"] for item in providers),
            "cached_input_tokens": sum(item["cached_input_tokens"] for item in providers),
            "total_tokens": sum(item["total_tokens"] for item in providers),
        },
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="JARVIS token usage ledger")
    parser.add_argument("--db", default="jarvis-data/usage.sqlite")
    sub = parser.add_subparsers(dest="command", required=True)
    record = sub.add_parser("record")
    record.add_argument("--provider", required=True)
    record.add_argument("--model", required=True)
    record.add_argument("--usage-json")
    record.add_argument("--input-tokens", type=int, default=0)
    record.add_argument("--output-tokens", type=int, default=0)
    report = sub.add_parser("report")
    report.add_argument("--day-utc")
    args = parser.parse_args()
    if args.command == "record":
        usage = json.loads(args.usage_json) if args.usage_json else {
            "input_tokens": args.input_tokens,
            "output_tokens": args.output_tokens,
        }
        result = record_usage(args.db, args.provider, args.model, usage)
    else:
        result = daily_report(args.db, args.day_utc)
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
