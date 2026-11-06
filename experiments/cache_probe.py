"""Liệt kê cache entry nghi bị cắt (không có \\boxed, độ dài lớn)."""

from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from config import CACHE_DIR, setup_utf8


def main() -> None:
    setup_utf8()
    for path in CACHE_DIR.rglob("*.json"):
        entry = json.loads(path.read_text(encoding="utf-8"))
        response = entry.get("response", {})
        text = response.get("text", "")
        if "\\boxed" not in text and len(text) > 800:
            print(f"{path.name[:12]} len={len(text)} finish={response.get('finish_reason')!r}")
            print("  HEAD:", text[:100].replace("\n", " "))
            print("  TAIL:", text[-100:].replace("\n", " "))


if __name__ == "__main__":
    main()
