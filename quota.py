"""Theo dõi quota request theo ngày cho từng provider.

State lưu trong ``data/logs/quota.json`` và tự reset khi sang ngày mới.
Đây là bộ đếm phía client, không thay thế quota thật của nhà cung cấp.
"""

from __future__ import annotations

import json
import os
from datetime import date
from threading import Lock

from config import DAILY_REQUEST_LIMITS, LOG_DIR

QUOTA_PATH = LOG_DIR / "quota.json"
_lock = Lock()


def _today() -> str:
    return date.today().isoformat()


def _load() -> dict:
    if not QUOTA_PATH.exists():
        return {"date": _today(), "counts": {}}
    try:
        with QUOTA_PATH.open(encoding="utf-8") as handle:
            state = json.load(handle)
    except (json.JSONDecodeError, OSError):
        return {"date": _today(), "counts": {}}

    if state.get("date") != _today():
        return {"date": _today(), "counts": {}}
    state.setdefault("counts", {})
    return state


def _save(state: dict) -> None:
    QUOTA_PATH.parent.mkdir(parents=True, exist_ok=True)
    temp_path = QUOTA_PATH.with_suffix(".tmp")
    with temp_path.open("w", encoding="utf-8") as handle:
        json.dump(state, handle, ensure_ascii=False, indent=2)
    os.replace(temp_path, QUOTA_PATH)


def limit_for(provider: str) -> int:
    """0 nghĩa là không giới hạn."""
    return int(DAILY_REQUEST_LIMITS.get(provider, 0))


def get_usage(provider: str) -> int:
    with _lock:
        return int(_load()["counts"].get(provider, 0))


def remaining(provider: str) -> int | None:
    limit = limit_for(provider)
    if limit <= 0:
        return None
    return max(0, limit - get_usage(provider))


def is_available(provider: str) -> bool:
    remaining_count = remaining(provider)
    return remaining_count is None or remaining_count > 0


def increment(provider: str, amount: int = 1) -> int:
    with _lock:
        state = _load()
        state["counts"][provider] = int(state["counts"].get(provider, 0)) + amount
        _save(state)
        return state["counts"][provider]


def mark_exhausted(provider: str) -> None:
    """Đánh dấu provider đã hết quota ngày (khi gặp 429)."""
    limit = limit_for(provider)
    value = limit if limit > 0 else 10**9
    with _lock:
        state = _load()
        state["counts"][provider] = max(int(state["counts"].get(provider, 0)), value)
        _save(state)


def snapshot() -> dict:
    state = _load()
    result = {}
    for provider in set(DAILY_REQUEST_LIMITS) | set(state["counts"]):
        result[provider] = {
            "used": int(state["counts"].get(provider, 0)),
            "limit": limit_for(provider),
            "remaining": remaining(provider),
        }
    return {"date": state["date"], "providers": result}
