"""Quét file theo mtime (bỏ qua thư mục nặng) và đếm cấu trúc project."""

from __future__ import annotations

import os
import stat
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SKIP_DIRS = {
    "node_modules", ".venv", ".git", "dist", "build", "__pycache__", ".pytest_cache",
    "android", "ios", ".freebuff", "kaggle_live", "kaggle_out_v14", "datasets",
    "models", "reports", ".cloud-attachments", ".vscode", ".github",
}
EXTS = {
    ".py", ".ts", ".tsx", ".md", ".ps1", ".yml", ".yaml", ".txt", ".json",
    ".css", ".html", ".toml", ".cfg", ".ini", ".sql", ".bat", ".cmd", ".sh",
}
NAMES = {".env.example", "Dockerfile", "docker-compose.yml", "package.json", "requirements.txt"}

CUTOFF = datetime(2026, 12, 17, 18, 0)


def main() -> None:
    newer: list[tuple[float, str]] = []
    all_files: list[str] = []
    for base, dirs, files in os.walk(ROOT):
        rel_base = Path(base).relative_to(ROOT)
        parts = set(rel_base.parts)
        if parts & SKIP_DIRS:
            dirs[:] = []
            continue
        if rel_base.parts and rel_base.parts[0] in {"data", "reports"}:
            dirs[:] = []
            continue
        dirs[:] = [d for d in dirs if d not in SKIP_DIRS]
        for name in files:
            path = Path(base) / name
            rel = path.relative_to(ROOT).as_posix()
            all_files.append(rel)
            if path.suffix.lower() in EXTS or name in NAMES or name == ".env.example":
                mtime = path.stat().st_mtime
                if mtime > CUTOFF.timestamp():
                    newer.append((mtime, rel))
    newer.sort()
    print("=== NEWER (sau 2026-12-17 18:00) ===")
    for mtime, rel in newer:
        print(datetime.fromtimestamp(mtime).strftime("%Y-%m-%d %H:%M"), rel)
    print(f"TOTAL NEWER: {len(newer)}")
    print(f"TOTAL FILES (khong tinh data/reports/models): {len(all_files)}")


if __name__ == "__main__":
    main()
