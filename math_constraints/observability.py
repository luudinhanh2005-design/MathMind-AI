"""Observability: ghi log lần chấm điểm và thống kê tỷ lệ ``UNKNOWN``.

Mục tiêu: biết dạng toán nào đang rơi vào ``UNKNOWN`` (không parse được LaTeX,
thiếu dữ kiện, vượt ngân sách...) để bổ sung rule.

Bật ghi log bằng biến môi trường::

    MATH_CONSTRAINTS_OBSERVABILITY=1
    MATH_CONSTRAINTS_OBSERVABILITY_PATH=reports/math_constraints/observability.jsonl

Mặc định **không ghi** để test/pipeline không tạo file ngoài ý muốn.
"""

from __future__ import annotations

import json
import os
import time
from pathlib import Path

from .status import ConstraintReport

_FLAG_ENV = "MATH_CONSTRAINTS_OBSERVABILITY"
_PATH_ENV = "MATH_CONSTRAINTS_OBSERVABILITY_PATH"
_DEFAULT_PATH = Path("reports") / "math_constraints" / "observability.jsonl"


def is_enabled() -> bool:
    """Ghi log có được bật không?"""

    return os.getenv(_FLAG_ENV, "0").strip().lower() in {"1", "true", "yes", "on"}


def log_path() -> Path:
    """Đường dẫn file JSONL (có thể ghi đè bằng biến môi trường)."""

    configured = os.getenv(_PATH_ENV, "").strip()
    return Path(configured) if configured else _DEFAULT_PATH


def _result_dict(item) -> dict:
    return {
        "rule_id": item.rule_id,
        "status": getattr(item.status, "value", str(item.status)),
        "message": item.message,
    }


def record_evaluation(
    report: ConstraintReport,
    *,
    question: str = "",
    answer: str = "",
    solution: str | None = None,
    source: str = "",
    path: str | Path | None = None,
) -> bool:
    """Ghi một dòng JSONL cho lần chấm điểm.

    Trả ``True`` nếu đã ghi. Chỉ ghi khi observability được bật **hoặc** caller
    truyền ``path`` tường minh.
    """

    target = Path(path) if path is not None else log_path()
    if path is None and not is_enabled():
        return False

    entry = {
        "ts": time.time(),
        "iso_time": time.strftime("%Y-%m-%dT%H:%M:%S"),
        "status": report.overall_status.value,
        "latency_ms": round(float(report.latency_ms or 0.0), 3),
        "question": (question or "")[:400],
        "answer": (answer or "")[:200],
        "solution_preview": (solution or "")[:200] if solution else "",
        "source": source,
        "results": [_result_dict(item) for item in report.results],
    }
    try:
        target.parent.mkdir(parents=True, exist_ok=True)
        with target.open("a", encoding="utf-8") as handle:
            handle.write(json.dumps(entry, ensure_ascii=False) + "\n")
        return True
    except OSError:
        return False


def maybe_record(
    report: ConstraintReport,
    *,
    question: str = "",
    answer: str = "",
    solution: str | None = None,
    source: str = "",
) -> bool:
    """Hook tiện dụng cho pipeline: chỉ ghi khi flag bật."""

    if not is_enabled():
        return False
    return record_evaluation(
        report,
        question=question,
        answer=answer,
        solution=solution,
        source=source,
    )


def summarize_unknown(
    path: str | Path | None = None,
    *,
    limit: int = 10,
) -> dict:
    """Đọc log JSONL và thống kê trạng thái, đặc biệt là ``UNKNOWN``.

    Trả về::

        {
            "total": int,
            "passed"/"failed"/"unknown": int,
            "unknown_rate": float,          # 0..1
            "by_rule": {rule_id: {"PASS": n, "FAIL": n, "UNKNOWN": n}},
            "top_unknown_rules": [(rule_id, count), ...],
            "unknown_examples": [question, ...],
        }
    """

    target = Path(path) if path is not None else log_path()
    summary = {
        "total": 0,
        "passed": 0,
        "failed": 0,
        "unknown": 0,
        "unknown_rate": 0.0,
        "by_rule": {},
        "top_unknown_rules": [],
        "unknown_examples": [],
        "path": str(target),
    }
    if not target.exists():
        return summary

    try:
        handle = target.open("r", encoding="utf-8")
    except OSError:
        return summary

    with handle:
        for line in handle:
            line = line.strip()
            if not line:
                continue
            try:
                entry = json.loads(line)
            except json.JSONDecodeError:
                continue
            summary["total"] += 1
            status = str(entry.get("status", "UNKNOWN")).upper()
            if status == "PASS":
                summary["passed"] += 1
            elif status == "FAIL":
                summary["failed"] += 1
            else:
                summary["unknown"] += 1
                question = str(entry.get("question", ""))
                if question and len(summary["unknown_examples"]) < limit:
                    summary["unknown_examples"].append(question)
            for item in entry.get("results", []):
                rule_id = str(item.get("rule_id", ""))
                rule_status = str(item.get("status", "UNKNOWN")).upper()
                bucket = summary["by_rule"].setdefault(
                    rule_id, {"PASS": 0, "FAIL": 0, "UNKNOWN": 0}
                )
                if rule_status in bucket:
                    bucket[rule_status] += 1

    if summary["total"]:
        summary["unknown_rate"] = summary["unknown"] / summary["total"]
    summary["top_unknown_rules"] = sorted(
        (
            (rule_id, counts["UNKNOWN"])
            for rule_id, counts in summary["by_rule"].items()
            if counts["UNKNOWN"]
        ),
        key=lambda pair: pair[1],
        reverse=True,
    )[:limit]
    return summary


def reset_log(path: str | Path | None = None) -> None:
    """Xoá file log (dùng trong test/CLI)."""

    target = Path(path) if path is not None else log_path()
    try:
        target.unlink()
    except FileNotFoundError:
        pass


__all__ = [
    "is_enabled",
    "log_path",
    "maybe_record",
    "record_evaluation",
    "reset_log",
    "summarize_unknown",
]
