"""Cache phản hồi LLM trên đĩa, tránh gọi lại cùng một câu hỏi."""

from __future__ import annotations

import hashlib
import json
import os
import time
from pathlib import Path

from config import CACHE_DIR, CACHE_TTL_DAYS


class ResponseCache:
    def __init__(self, directory: Path = CACHE_DIR, ttl_days: int = CACHE_TTL_DAYS):
        self.directory = Path(directory)
        self.ttl_seconds = max(0, ttl_days) * 86400

    def key_for(
        self,
        provider: str,
        model: str,
        messages: list[dict],
        temperature: float,
        max_tokens: int,
        reasoning_effort: str | None = None,
    ) -> str:
        payload = {
            "provider": provider,
            "model": model,
            "messages": messages,
            "temperature": round(float(temperature), 4),
            "max_tokens": int(max_tokens),
            "reasoning_effort": reasoning_effort,
        }
        raw = json.dumps(payload, ensure_ascii=False, sort_keys=True)
        return hashlib.sha256(raw.encode("utf-8")).hexdigest()

    def _path(self, key: str) -> Path:
        return self.directory / key[:2] / f"{key}.json"

    def get(self, key: str) -> dict | None:
        path = self._path(key)
        if not path.exists():
            return None
        try:
            with path.open(encoding="utf-8") as handle:
                entry = json.load(handle)
        except (json.JSONDecodeError, OSError):
            return None
        if self.ttl_seconds:
            created = float(entry.get("created_at", 0))
            if time.time() - created > self.ttl_seconds:
                return None
        return entry.get("response")

    def set(self, key: str, response: dict) -> None:
        path = self._path(key)
        path.parent.mkdir(parents=True, exist_ok=True)
        entry = {"created_at": time.time(), "response": response}
        temp_path = path.with_suffix(".tmp")
        with temp_path.open("w", encoding="utf-8") as handle:
            json.dump(entry, handle, ensure_ascii=False, indent=2)
        os.replace(temp_path, path)

    def clear(self) -> int:
        removed = 0
        if not self.directory.exists():
            return removed
        for path in self.directory.rglob("*.json"):
            try:
                path.unlink()
                removed += 1
            except OSError:
                pass
        return removed
