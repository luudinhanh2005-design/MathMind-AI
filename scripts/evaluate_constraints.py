"""Đo bộ case ràng buộc (trap + valid) cho ``math_constraints``.

Chạy deterministic, không gọi LLM:

    PYTHONPATH=. python scripts/evaluate_constraints.py

Kết quả:
- catch rate trên ``trap_cases.csv`` (kỳ vọng FAIL)
- false-reject trên ``valid_cases.csv`` (kỳ vọng KHÔNG FAIL)
- latency p50/p95
- báo cáo CSV/JSON (tùy chọn)
"""

from __future__ import annotations

import argparse
import csv
import json
import statistics
import subprocess
import sys
import time
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

if hasattr(sys.stdout, "reconfigure"):
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:  # noqa: BLE001 - console không hỗ trợ thì bỏ qua
        pass

from math_constraints import (
    check_answer,
    check_geometry_givens,
    check_pre_solve,
    check_roots,
)
from math_constraints.status import ConstraintResult, Status, make_report

BASE_DIR = Path(__file__).resolve().parents[1]
DEFAULT_TRAP = BASE_DIR / "data" / "evaluation" / "constraints" / "trap_cases.csv"
DEFAULT_VALID = BASE_DIR / "data" / "evaluation" / "constraints" / "valid_cases.csv"
DEFAULT_JSON_OUT = BASE_DIR / "reports" / "math_constraints" / "benchmark_latest.json"
DEFAULT_CSV_OUT = BASE_DIR / "reports" / "math_constraints" / "benchmark_latest.csv"


def _read_cases(path: Path) -> list[dict[str, str]]:
    with path.open(encoding="utf-8-sig", newline="") as handle:
        return list(csv.DictReader(handle))


def _run_case(row: dict[str, str]):
    stage = (row.get("stage") or "").strip().lower()
    question = row.get("question") or ""
    if stage == "pre_solve":
        return check_pre_solve(question)
    if stage == "geometry":
        return make_report(check_geometry_givens(question))
    if stage == "answer":
        return check_answer(question, row.get("answer") or "")
    if stage == "roots":
        roots = [item.strip() for item in (row.get("roots") or "").split("|") if item.strip()]
        return make_report(check_roots(question, roots))
    if stage == "cmp":
        # Benchmark đo CMP-01 *như khi được bật*; production vẫn gate bằng env.
        import math_constraints.completeness as completeness

        previous = completeness.CMP_ENABLED
        completeness.CMP_ENABLED = True
        try:
            result = completeness.check_missing_roots(
                question, row.get("answer") or ""
            )
        finally:
            completeness.CMP_ENABLED = previous
        return make_report([result] if result is not None else [])
    if stage == "trig":
        from math_constraints.trig_rules import (
            check_angle_ambiguity,
            check_trig_range,
        )

        trig_results = []
        range_result = check_trig_range(question)
        if range_result is not None:
            trig_results.append(range_result)
        ambiguity_result = check_angle_ambiguity(
            question, row.get("answer") or ""
        )
        if ambiguity_result is not None:
            trig_results.append(ambiguity_result)
        return make_report(trig_results)
    if stage == "compare":
        # So hai đáp án (answer vs reference trong cột roots) qua compare_answers.
        import answer_equivalence as ae

        previous = ae.ANSWER_SETS_ENABLED
        ae.ANSWER_SETS_ENABLED = True
        try:
            comparison = ae.compare_answers(
                row.get("answer") or "", row.get("roots") or ""
            )
        finally:
            ae.ANSWER_SETS_ENABLED = previous
        verdict = str(comparison.get("verdict", "")).upper()
        status = {
            "PASS": Status.PASS,
            "FAIL": Status.FAIL,
        }.get(verdict, Status.UNKNOWN)
        method = str(comparison.get("method") or "compare").upper()
        rule_id = "UNIT_CONFLICT" if method == "UNIT_CONFLICT" else method
        return make_report(
            [
                ConstraintResult(
                    rule_id=rule_id,
                    status=status,
                    message=str(comparison.get("detail", {}).get("reason", "")),
                )
            ]
        )
    raise ValueError(f"stage không hợp lệ: {stage!r}")


def _evaluate(path: Path, warmup: bool = True) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    rows = _read_cases(path)
    records: list[dict[str, Any]] = []
    latencies: list[float] = []
    warmup_ms = 0.0

    # Chạy nóng máy trước khi đo: tách chi phí cold-start (import/parse lần đầu)
    # khỏi tốc độ thật của từng case.
    if warmup and rows:
        started_warmup = time.perf_counter()
        for row in rows:
            try:
                _run_case(row)
            except Exception:  # noqa: BLE001 - warmup không được làm hỏng benchmark
                pass
        warmup_ms = (time.perf_counter() - started_warmup) * 1000

    for row in rows:
        started = time.perf_counter()
        try:
            report = _run_case(row)
            error = ""
        except Exception as exc:  # noqa: BLE001 - benchmark phải báo lỗi từng case
            report = None
            error = f"{type(exc).__name__}: {exc}"
        latency_ms = (time.perf_counter() - started) * 1000
        latencies.append(latency_ms)

        expected = (row.get("expected_status") or "").strip().upper()
        expected_rule = (row.get("expected_rule") or "").strip().upper()
        overall = report.overall_status.value if report else "ERROR"
        results = (
            [
                {"rule_id": item.rule_id, "status": item.status.value, "message": item.message}
                for item in report.results
            ]
            if report
            else []
        )
        matched_rule = None
        if expected_rule:
            for item in results:
                if item["rule_id"].upper() == expected_rule:
                    # Khi mong đợi FAIL, ưu tiên lấy item có status FAIL
                    # (tránh bị-blinded bởi item cùng rule_id nhưng status khác).
                    if expected == "FAIL" and item["status"] == Status.FAIL.value:
                        matched_rule = item
                        break
                    if matched_rule is None:
                        matched_rule = item

        if error:
            ok = False
        elif expected == "NO_FAIL":
            ok = overall != Status.FAIL.value
        elif expected == "FAIL":
            ok = overall == Status.FAIL.value and (
                matched_rule is None or matched_rule["status"] == Status.FAIL.value
            )
        elif expected in {"PASS", "UNKNOWN"}:
            ok = overall == expected
        else:
            ok = False

        records.append(
            {
                "id": row.get("id", ""),
                "category": row.get("category", ""),
                "stage": row.get("stage", ""),
                "question": row.get("question", ""),
                "expected_status": expected,
                "expected_rule": expected_rule,
                "actual_status": overall,
                "matched_rule": matched_rule,
                "results": results,
                "ok": ok,
                "error": error,
                "latency_ms": round(latency_ms, 2),
            }
        )

    trap_records = [record for record in records if record["expected_status"] == "FAIL"]
    valid_records = [record for record in records if record["expected_status"] == "NO_FAIL"]
    trap_hits = sum(1 for record in trap_records if record["ok"])
    false_rejects = [record for record in valid_records if record["actual_status"] == Status.FAIL.value]
    sorted_latencies = sorted(latencies) if latencies else [0.0]

    by_category: dict[str, dict[str, Any]] = {}
    for record in records:
        cat = record["category"] or "unknown"
        bucket = by_category.setdefault(
            cat,
            {"total": 0, "ok": 0, "fail": 0, "actual": Counter()},
        )
        bucket["total"] += 1
        bucket["ok" if record["ok"] else "fail"] += 1
        bucket["actual"][record["actual_status"]] += 1

    by_rule: dict[str, dict[str, Any]] = {}
    for record in trap_records:
        rule = record["expected_rule"] or "ANY"
        bucket = by_rule.setdefault(rule, {"total": 0, "caught": 0})
        bucket["total"] += 1
        if record["ok"]:
            bucket["caught"] += 1
    for rule, bucket in by_rule.items():
        bucket["catch_rate"] = round(bucket["caught"] / bucket["total"] * 100, 2)

    summary = {
        "file": str(path),
        "total": len(records),
        "passed": sum(1 for record in records if record["ok"]),
        "failed": sum(1 for record in records if not record["ok"]),
        "trap_total": len(trap_records),
        "trap_hits": trap_hits,
        "catch_rate": round(trap_hits / len(trap_records) * 100, 2) if trap_records else None,
        "valid_total": len(valid_records),
        "false_rejects": len(false_rejects),
        "false_reject_rate": round(len(false_rejects) / len(valid_records) * 100, 2)
        if valid_records
        else None,
        "latency_p50_ms": round(statistics.median(sorted_latencies), 2),
        "latency_p95_ms": round(sorted_latencies[max(0, int(len(sorted_latencies) * 0.95) - 1)], 2),
        "latency_max_ms": round(max(sorted_latencies), 2),
        "warmup_ms": round(warmup_ms, 2),
        "tokens_added": 0,
        "confusion": dict(Counter(record["actual_status"] for record in records)),
        "by_category": by_category,
        "by_rule": by_rule,
        "false_reject_cases": [
            {"id": r["id"], "question": r["question"], "results": r["results"]} for r in false_rejects
        ],
    }
    return records, summary


def _detection_metrics(
    trap_summary: dict[str, Any], valid_summary: dict[str, Any]
) -> dict[str, float]:
    """Precision/Recall/F1 cho bài toán "bắt trap, không chấm oan"."""

    true_positive = int(trap_summary.get("trap_hits") or 0)
    trap_total = int(trap_summary.get("trap_total") or 0)
    false_positive = int(valid_summary.get("false_rejects") or 0)
    false_negative = max(trap_total - true_positive, 0)
    precision = (
        true_positive / (true_positive + false_positive)
        if true_positive + false_positive
        else 1.0
    )
    recall = (
        true_positive / (true_positive + false_negative)
        if true_positive + false_negative
        else 1.0
    )
    f1 = (
        2 * precision * recall / (precision + recall)
        if precision + recall
        else 0.0
    )
    return {
        "true_positive": true_positive,
        "false_positive": false_positive,
        "false_negative": false_negative,
        "precision": round(precision, 4),
        "recall": round(recall, 4),
        "f1": round(f1, 4),
    }


def _category_metrics(records: list[dict[str, Any]]) -> dict[str, dict[str, Any]]:
    """Precision/recall/F1 theo từng nhóm trên dữ liệu trap + valid đã gộp."""

    grouped: dict[str, dict[str, int]] = {}
    for record in records:
        category = record.get("category") or "unknown"
        bucket = grouped.setdefault(
            category, {"tp": 0, "fp": 0, "fn": 0}
        )
        expected = record.get("expected_status")
        actual = record.get("actual_status")
        if expected == "FAIL":
            if actual == Status.FAIL.value:
                bucket["tp"] += 1
            else:
                bucket["fn"] += 1
        elif expected == "NO_FAIL" and actual == Status.FAIL.value:
            bucket["fp"] += 1

    metrics: dict[str, dict[str, Any]] = {}
    for category, bucket in sorted(grouped.items()):
        true_positive = bucket["tp"]
        false_positive = bucket["fp"]
        false_negative = bucket["fn"]
        precision = (
            true_positive / (true_positive + false_positive)
            if true_positive + false_positive
            else None
        )
        recall = (
            true_positive / (true_positive + false_negative)
            if true_positive + false_negative
            else None
        )
        f1 = (
            2 * precision * recall / (precision + recall)
            if precision is not None and recall is not None and precision + recall
            else None
        )
        metrics[category] = {
            "true_positive": true_positive,
            "false_positive": false_positive,
            "false_negative": false_negative,
            "precision": round(precision, 4) if precision is not None else None,
            "recall": round(recall, 4) if recall is not None else None,
            "f1": round(f1, 4) if f1 is not None else None,
        }
    return metrics


def _git_commit() -> str | None:
    try:
        completed = subprocess.run(
            ["git", "rev-parse", "--short", "HEAD"],
            cwd=str(BASE_DIR),
            capture_output=True,
            text=True,
            timeout=3,
        )
        return completed.stdout.strip() or None
    except Exception:  # noqa: BLE001 - không có git vẫn chạy được
        return None


def _print_summary(summary: dict[str, Any]) -> None:
    print(f"\n== {Path(summary['file']).name} ==")
    print(f"cases: {summary['passed']}/{summary['total']} đạt")
    if summary["trap_total"]:
        print(f"trap: {summary['trap_hits']}/{summary['trap_total']} ({summary['catch_rate']}%)")
    if summary["valid_total"]:
        print(
            f"valid: {summary['valid_total'] - summary['false_rejects']}/"
            f"{summary['valid_total']} không bị chấm oan (false-reject {summary['false_reject_rate']}%)"
        )
    if summary.get("confusion"):
        print(f"phân bố trạng thái: {summary['confusion']}")
    print(
        f"latency: p50={summary['latency_p50_ms']}ms, "
        f"p95={summary['latency_p95_ms']}ms, max={summary['latency_max_ms']}ms"
    )
    print(f"warmup (không tính vào p50/p95): {summary['warmup_ms']}ms")
    print(f"token thêm: {summary['tokens_added']}")
    if summary.get("by_category"):
        print("theo nhóm:")
        for category, bucket in sorted(summary["by_category"].items()):
            actual = bucket.get("actual", {})
            suffix = f" ({actual})" if actual else ""
            print(f"  - {category}: {bucket['ok']}/{bucket['total']}{suffix}")


def _write_csv_report(path: Path, records: list[dict[str, Any]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fields = [
        "id",
        "category",
        "stage",
        "expected_status",
        "expected_rule",
        "actual_status",
        "ok",
        "latency_ms",
        "question",
        "error",
    ]
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields)
        writer.writeheader()
        for record in records:
            writer.writerow({key: record.get(key, "") for key in fields})


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--trap", type=Path, default=DEFAULT_TRAP)
    parser.add_argument("--valid", type=Path, default=DEFAULT_VALID)
    parser.add_argument("--json-out", type=Path, default=DEFAULT_JSON_OUT)
    parser.add_argument("--csv-out", type=Path, default=DEFAULT_CSV_OUT)
    parser.add_argument("--show-failures", action="store_true", help="In chi tiết các case không đạt.")
    parser.add_argument(
        "--no-write",
        action="store_true",
        help="Không ghi report JSON/CSV (chỉ in ra console).",
    )
    parser.add_argument(
        "--min-trap",
        type=float,
        default=None,
        help="Ngưỡng catch rate tối thiểu của trap (%%), trả mã lỗi nếu thấp hơn.",
    )
    parser.add_argument(
        "--max-false-reject",
        type=float,
        default=None,
        help="Ngưỡng false-reject tối đa của valid (%%), trả mã lỗi nếu cao hơn.",
    )
    parser.add_argument(
        "--no-warmup",
        action="store_true",
        help="Không chạy nóng máy trước khi đo (giữ hành vi cũ).",
    )
    args = parser.parse_args()

    if args.no_write:
        args.json_out = None
        args.csv_out = None

    trap_records, trap_summary = _evaluate(args.trap, warmup=not args.no_warmup)
    valid_records, valid_summary = _evaluate(args.valid, warmup=not args.no_warmup)
    metrics = _detection_metrics(trap_summary, valid_summary)
    trap_summary.update(metrics)
    valid_summary.update(metrics)
    _print_summary(trap_summary)
    _print_summary(valid_summary)
    print(
        "\nprecision={precision:.4f}, recall={recall:.4f}, f1={f1:.4f} "
        "(TP={true_positive}, FP={false_positive}, FN={false_negative})".format(**metrics)
    )

    combined = trap_records + valid_records
    if args.show_failures:
        for record in combined:
            if not record["ok"]:
                print(
                    f"FAIL CASE {record['id']}: expected={record['expected_status']} "
                    f"rule={record['expected_rule'] or '-'} actual={record['actual_status']} | {record['question']}"
                )
                if record["error"]:
                    print(f"  error: {record['error']}")
                elif record["results"]:
                    print(f"  results: {record['results']}")

    if args.json_out:
        args.json_out.parent.mkdir(parents=True, exist_ok=True)
        args.json_out.write_text(
            json.dumps(
                {
                    "schema_version": 2,
                    "generated_at": datetime.now(timezone.utc).isoformat(),
                    "git_commit": _git_commit(),
                    "trap": trap_summary,
                    "valid": valid_summary,
                    "category_metrics": _category_metrics(combined),
                    "trap_cases": trap_records,
                    "valid_cases": valid_records,
                },
                ensure_ascii=False,
                indent=2,
            ),
            encoding="utf-8",
        )
    if args.csv_out:
        _write_csv_report(args.csv_out, combined)

    if args.json_out:
        print(f"\nreport json: {args.json_out}")
    if args.csv_out:
        print(f"report csv: {args.csv_out}")

    failed = trap_summary["failed"] != 0 or valid_summary["failed"] != 0
    if args.min_trap is not None:
        catch_rate = trap_summary.get("catch_rate")
        if catch_rate is None or catch_rate < args.min_trap:
            print(f"KHÔNG ĐẠT: trap {catch_rate}% < ngưỡng {args.min_trap}%")
            failed = True
    if args.max_false_reject is not None:
        false_reject = valid_summary.get("false_reject_rate")
        if false_reject is None or false_reject > args.max_false_reject:
            print(f"KHÔNG ĐẠT: false-reject {false_reject}% > ngưỡng {args.max_false_reject}%")
            failed = True
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
