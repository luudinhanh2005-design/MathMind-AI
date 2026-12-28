"""Dựng bộ benchmark chuẩn (canonical) từ các bộ đề rời trong repo.

Mục tiêu: một file CSV duy nhất, một schema duy nhất, có manifest (hash, số ca,
phân bố nguồn/chủ đề/độ khó) để mọi báo cáo sau này so sánh được với nhau.

Chạy:
    python scripts/build_canonical_benchmark.py

Ghi ra:
    data/evaluation/benchmark/canonical_v1.csv
    data/evaluation/benchmark/canonical_v1.manifest.json

Nguyên tắc: chỉ gộp dữ liệu đã có, không sinh đề mới, không bịa đáp án.
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import re
import time
from pathlib import Path
from typing import Any, Iterable

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_OUT = ROOT / "data" / "evaluation" / "benchmark" / "canonical_v1.csv"

# Nguồn đề: (đường dẫn, tên nguồn). Thứ tự này cũng là ưu tiên khi trùng đề.
SOURCES: tuple[tuple[str, str], ...] = (
    ("data/evaluation/rag_eval_100.csv", "rag_eval_100"),
    ("data/evaluation/rag_eval_geometry.csv", "rag_eval_geometry"),
    ("data/evaluation/baseline_hard.csv", "baseline_hard"),
)

LEVEL_TO_DIFFICULTY = {
    "level 1": "Dễ",
    "level 2": "Dễ",
    "level 3": "Trung bình",
    "level 4": "Khó",
    "level 5": "Khó",
}

EQUATION_HINTS = (
    "equation",
    "quadratic",
    "expression",
    "polynomial",
    "function",
    "inequality",
    "system",
)
NUMBER_HINTS = (
    "number theory",
    "divisibility",
    "counting",
    "combinatorics",
    "probability",
    "arithmetic",
)


def _read_rows(path: Path) -> list[dict[str, str]]:
    with open(path, encoding="utf-8-sig", newline="") as handle:
        return [dict(row) for row in csv.DictReader(handle)]


def _clean(text: Any) -> str:
    return re.sub(r"\s+", " ", str(text or "")).strip()


def _dedupe_key(question: str) -> str:
    text = question.lower()
    text = text.replace("$", "").replace("\\left", "").replace("\\right", "")
    text = re.sub(r"[^0-9a-zà-ỹ]+", " ", text)
    return re.sub(r"\s+", " ", text).strip()


def classify_topic(labels: str, subject: str = "") -> str:
    """Chủ đề thô từ nhãn có sẵn. Không đoán khi nhãn trống."""
    text = f"{labels} {subject}".lower()
    if "geometry" in text:
        return "Hình học"
    if any(hint in text for hint in EQUATION_HINTS):
        return "Đại số"
    if any(hint in text for hint in NUMBER_HINTS):
        return "Số học & Tổ hợp"
    if not text.strip():
        return "Chưa gán"
    return "Khác"


def _cases_from_rag_eval(rows: Iterable[dict[str, str]], source: str) -> list[dict[str, str]]:
    cases: list[dict[str, str]] = []
    for row in rows:
        question = _clean(row.get("problem_vi"))
        answer = _clean(row.get("reference_answer"))
        if not question or not answer:
            continue
        labels = _clean(row.get("labels"))
        subject = _clean(row.get("subject"))
        cases.append(
            {
                "question": question,
                "reference_answer": answer,
                "topic": classify_topic(labels, subject),
                "labels": labels,
                "level": _clean(row.get("level")),
                "difficulty": LEVEL_TO_DIFFICULTY.get(_clean(row.get("level")).lower(), "Chưa gán"),
                "source": source,
                "has_diagram": _clean(row.get("has_diagram")),
                "diagram_code": _clean(row.get("diagram_code")),
            }
        )
    return cases


def _cases_from_hard(rows: Iterable[dict[str, str]], source: str) -> list[dict[str, str]]:
    cases: list[dict[str, str]] = []
    for row in rows:
        question = _clean(row.get("question") or row.get("problem_vi"))
        answer = _clean(row.get("reference") or row.get("reference_answer"))
        if not question or not answer:
            continue
        level = _clean(row.get("level"))
        cases.append(
            {
                "question": question,
                "reference_answer": answer,
                "topic": "Chưa gán",
                "labels": "",
                "level": level,
                "difficulty": LEVEL_TO_DIFFICULTY.get(level.lower(), "Chưa gán"),
                "source": source,
                "has_diagram": "",
                "diagram_code": "",
            }
        )
    return cases


def build(out_path: Path) -> dict[str, Any]:
    collected: list[dict[str, str]] = []
    per_source: dict[str, int] = {}
    for relative, source in SOURCES:
        path = ROOT / relative
        if not path.is_file():
            raise SystemExit(f"Thiếu file nguồn: {path}")
        rows = _read_rows(path)
        cases = (
            _cases_from_hard(rows, source)
            if source == "baseline_hard"
            else _cases_from_rag_eval(rows, source)
        )
        per_source[source] = len(cases)
        collected.extend(cases)

    seen: dict[str, int] = {}
    unique: list[dict[str, str]] = []
    duplicates = 0
    for case in collected:
        key = _dedupe_key(case["question"])
        if key in seen:
            duplicates += 1
            continue
        seen[key] = len(unique)
        unique.append(case)

    fields = [
        "id",
        "question",
        "reference_answer",
        "topic",
        "difficulty",
        "level",
        "source",
        "labels",
        "has_diagram",
        "diagram_code",
    ]
    out_path.parent.mkdir(parents=True, exist_ok=True)
    for index, case in enumerate(unique, start=1):
        case["id"] = f"C{index:04d}"

    with open(out_path, "w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields)
        writer.writeheader()
        for case in unique:
            writer.writerow({name: case.get(name, "") for name in fields})

    digest = hashlib.sha256(out_path.read_bytes()).hexdigest()
    manifest = {
        "schema_version": 1,
        "generated_at": time.strftime("%Y-%m-%dT%H:%M:%S%z"),
        "path": str(out_path.relative_to(ROOT)).replace("\\", "/"),
        "sha256": digest,
        "rows": len(unique),
        "duplicates_removed": duplicates,
        "sources": per_source,
        "by_topic": _counts(unique, "topic"),
        "by_difficulty": _counts(unique, "difficulty"),
        "by_source": _counts(unique, "source"),
        "notes": [
            "Gộp từ các bộ đề đã có; không sinh đề mới.",
            "Đáp án tham chiếu giữ nguyên như bộ gốc.",
            "Bộ hard không có nhãn chủ đề nên topic = 'Chưa gán'.",
        ],
    }
    manifest_path = out_path.with_suffix(".manifest.json")
    manifest_path.write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    return manifest


def _counts(rows: list[dict[str, str]], field: str) -> dict[str, int]:
    counts: dict[str, int] = {}
    for row in rows:
        key = row.get(field) or "Chưa gán"
        counts[key] = counts.get(key, 0) + 1
    return dict(sorted(counts.items(), key=lambda item: -item[1]))


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", default=str(DEFAULT_OUT))
    args = parser.parse_args()

    manifest = build(Path(args.out))
    print(json.dumps(manifest, ensure_ascii=False, indent=2))
    print(f"\n[canonical] ghi {manifest['rows']} ca -> {manifest['path']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
