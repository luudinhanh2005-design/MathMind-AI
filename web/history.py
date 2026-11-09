"""Lưu lịch sử hỏi-đáp và cài đặt UI vào SQLite.

Tách khỏi ``.env``: key/model vẫn nằm trong ``.env``; ở đây chỉ lưu lịch sử
chạy và tuỳ chọn giao diện (theme, top_k, ...).
"""

from __future__ import annotations

import json
import sqlite3
from datetime import datetime
from pathlib import Path

from config import DATA_DIR

HISTORY_DB = DATA_DIR / "ui" / "history.db"


def db_path() -> Path:
    HISTORY_DB.parent.mkdir(parents=True, exist_ok=True)
    return HISTORY_DB


def _connect() -> sqlite3.Connection:
    conn = sqlite3.connect(str(db_path()))
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL")
    return conn


def init_db() -> None:
    with _connect() as conn:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS runs (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                created_at TEXT NOT NULL,
                question TEXT NOT NULL,
                answer TEXT NOT NULL DEFAULT '',
                final_answer TEXT NOT NULL DEFAULT '',
                provider TEXT NOT NULL DEFAULT '',
                model TEXT NOT NULL DEFAULT '',
                difficulty TEXT NOT NULL DEFAULT '',
                latency REAL NOT NULL DEFAULT 0,
                top_k INTEGER NOT NULL DEFAULT 0,
                reasoning_effort TEXT NOT NULL DEFAULT '',
                used_rag INTEGER NOT NULL DEFAULT 1,
                cached INTEGER NOT NULL DEFAULT 0,
                verification_status TEXT,
                verification_method TEXT,
                sources_json TEXT NOT NULL DEFAULT '[]',
                figure_path TEXT NOT NULL DEFAULT '',
                explanation TEXT NOT NULL DEFAULT ''
            )
            """
        )
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS settings (
                key TEXT PRIMARY KEY,
                value TEXT NOT NULL
            )
            """
        )


def insert_run(record: dict) -> int:
    created = datetime.now().astimezone().isoformat(timespec="seconds")
    with _connect() as conn:
        cursor = conn.execute(
            """
            INSERT INTO runs (
                created_at, question, answer, final_answer, provider, model,
                difficulty, latency, top_k, reasoning_effort, used_rag, cached,
                verification_status, verification_method, sources_json,
                figure_path, explanation
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                created,
                record.get("question", ""),
                record.get("answer", ""),
                record.get("final_answer", ""),
                record.get("provider", ""),
                record.get("model", ""),
                record.get("difficulty", ""),
                float(record.get("latency") or 0),
                int(record.get("top_k") or 0),
                record.get("reasoning_effort", ""),
                1 if record.get("used_rag") else 0,
                1 if record.get("cached") else 0,
                record.get("verification_status"),
                record.get("verification_method"),
                json.dumps(record.get("sources", []), ensure_ascii=False),
                record.get("figure_path", ""),
                record.get("explanation", ""),
            ),
        )
        return int(cursor.lastrowid)


def list_runs(limit: int = 30, offset: int = 0) -> list[dict]:
    with _connect() as conn:
        rows = conn.execute(
            """
            SELECT id, created_at, question, final_answer, provider, model,
                   difficulty, verification_status, used_rag
            FROM runs
            ORDER BY id DESC
            LIMIT ? OFFSET ?
            """,
            (limit, offset),
        ).fetchall()
    return [dict(row) for row in rows]


def get_run(run_id: int) -> dict | None:
    with _connect() as conn:
        row = conn.execute(
            "SELECT * FROM runs WHERE id = ?", (run_id,)
        ).fetchone()
    if row is None:
        return None
    item = dict(row)
    try:
        item["sources"] = json.loads(item.pop("sources_json", "[]") or "[]")
    except json.JSONDecodeError:
        item["sources"] = []
    return item


def delete_run(run_id: int) -> bool:
    with _connect() as conn:
        cursor = conn.execute("DELETE FROM runs WHERE id = ?", (run_id,))
        return cursor.rowcount > 0


def clear_runs() -> int:
    with _connect() as conn:
        cursor = conn.execute("DELETE FROM runs")
        return int(cursor.rowcount)


def get_settings() -> dict[str, str]:
    with _connect() as conn:
        rows = conn.execute("SELECT key, value FROM settings").fetchall()
    return {row["key"]: row["value"] for row in rows}


def set_settings(mapping: dict[str, str]) -> None:
    with _connect() as conn:
        for key, value in mapping.items():
            conn.execute(
                "INSERT OR REPLACE INTO settings (key, value) VALUES (?, ?)",
                (str(key), str(value)),
            )
