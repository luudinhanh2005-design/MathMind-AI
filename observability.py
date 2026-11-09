"""Ghi log có cấu trúc cho từng lần trả lời (JSONL).

Mỗi câu trả lời ghi một dòng vào ``data/logs/runs.jsonl`` để có thể trả lời:
- Câu này chậm bao lâu, tốn bao nhiêu token?
- Sai vì retrieval, vì model, vì bị cắt token, hay vì verifier?
- Kết quả này được tạo bởi commit nào, prompt phiên bản nào, cấu hình nào?

Ghi log không bao giờ được làm hỏng câu trả lời: mọi lỗi ghi file đều bị nuốt.
"""

from __future__ import annotations

import hashlib
import json
import subprocess
import threading
from datetime import datetime, timezone
from pathlib import Path

from config import (
    BASE_DIR,
    RUN_LOG_ENABLED,
    RUN_LOG_PATH,
    runtime_config,
)

_lock = threading.Lock()
_git_commit: str | None = None
_config_hash: str | None = None


def git_commit() -> str:
    """Commit hiện tại (ngắn), hoặc "unknown" khi không phải git repo."""
    global _git_commit
    if _git_commit is not None:
        return _git_commit
    try:
        output = subprocess.check_output(
            ["git", "rev-parse", "--short", "HEAD"],
            cwd=str(BASE_DIR),
            stderr=subprocess.DEVNULL,
            timeout=5,
        )
        _git_commit = output.decode("utf-8", errors="replace").strip() or "unknown"
    except Exception:  # noqa: BLE001 - không có git vẫn phải chạy được
        _git_commit = "unknown"
    return _git_commit


def config_hash() -> str:
    """Băm cấu hình hiệu lực để biết hai lần chạy có cùng thiết lập không."""
    global _config_hash
    if _config_hash is not None:
        return _config_hash
    payload = json.dumps(runtime_config(), ensure_ascii=False, sort_keys=True)
    _config_hash = hashlib.sha1(payload.encode("utf-8")).hexdigest()[:12]
    return _config_hash


def build_record(**fields) -> dict:
    """Ghép metadata chung (thời gian, commit, config) với số liệu của câu hỏi."""
    record = {
        "ts": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "git_commit": git_commit(),
        "config_hash": config_hash(),
    }
    record.update(fields)
    return record


def log_run(record: dict) -> None:
    """Append một record vào file JSONL. Lỗi ghi log không ảnh hưởng pipeline."""
    if not RUN_LOG_ENABLED:
        return
    try:
        path = Path(RUN_LOG_PATH)
        path.parent.mkdir(parents=True, exist_ok=True)
        line = json.dumps(record, ensure_ascii=False, default=str)
        with _lock:
            with path.open("a", encoding="utf-8") as handle:
                handle.write(line + "\n")
    except Exception:  # noqa: BLE001 - log lỗi không được làm hỏng câu trả lời
        return


def read_runs(path: Path | str | None = None) -> list[dict]:
    """Đọc toàn bộ log (dùng cho phân tích). Bỏ qua dòng hỏng."""
    target = Path(path or RUN_LOG_PATH)
    if not target.exists():
        return []
    records: list[dict] = []
    with target.open(encoding="utf-8") as handle:
        for line in handle:
            line = line.strip()
            if not line:
                continue
            try:
                records.append(json.loads(line))
            except json.JSONDecodeError:
                continue
    return records
