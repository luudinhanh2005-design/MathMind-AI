"""Checkpoint tối giản cho orchestration.

Mặc định không lưu câu hỏi/nội dung học sinh ra đĩa. Nếu bật
``V2_CHECKPOINT_ENABLED=1`` thì chỉ lưu trạng thái kỹ thuật (không lưu đáp án
đầy đủ) vào ``data/cache/v2_checkpoints`` để debug.
"""

from __future__ import annotations

import json
import os
import time
from pathlib import Path
from typing import Any

from ai_engine.settings import BASE_DIR

_ENABLED = os.getenv("V2_CHECKPOINT_ENABLED", "0").strip().lower() in {
    "1",
    "true",
    "yes",
}
_DIR = BASE_DIR / "data" / "cache" / "v2_checkpoints"


def save(state: dict[str, Any]) -> None:
    if not _ENABLED:
        return
    _DIR.mkdir(parents=True, exist_ok=True)
    safe = {
        "execution_status": state.get("execution_status"),
        "provider_used": state.get("provider_used"),
        "difficulty": state.get("difficulty"),
        "question_type": state.get("question_type"),
        "local_attempts": state.get("local_attempts"),
        "fallback_used": state.get("fallback_used"),
        "fallback_reason": state.get("fallback_reason"),
        "evaluation": state.get("evaluation"),
        "nodes_executed": state.get("nodes_executed", []),
    }
    path = _DIR / f"{int(time.time() * 1000)}.json"
    path.write_text(json.dumps(safe, ensure_ascii=False, indent=2), encoding="utf-8")


def load_latest() -> dict[str, Any] | None:
    if not _ENABLED or not _DIR.is_dir():
        return None
    files = sorted(_DIR.glob("*.json"))
    if not files:
        return None
    try:
        return json.loads(files[-1].read_text(encoding="utf-8"))
    except Exception:  # noqa: BLE001
        return None
