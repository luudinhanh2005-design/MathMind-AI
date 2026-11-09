"""So sánh hai report eval của ``evaluate_rag.py``.

Chạy:
    python compare_reports.py data/evaluation/old_report.json data/evaluation/new_report.json
    python compare_reports.py old.json new.json --markdown data/evaluation/compare.md

Mục tiêu: trả lời nhanh "lần này tốt hơn lần trước ở đâu?" thay vì đọc JSON bằng mắt.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from config import setup_utf8

# (khóa trong report, nhãn hiển thị, đơn vị, tốt hơn khi tăng?)
METRICS = (
    ("num_evaluated", "Số câu chấm", "", True),
    ("accuracy", "Accuracy", "%", True),
    ("mean_latency", "Latency TB", "s", False),
    ("cache_hit_rate", "Cache hit", "%", True),
    ("rag_rate", "RAG dùng được", "%", True),
    ("truncated", "Output bị cắt", "", False),
    ("total_tokens", "Tổng token", "", False),
)


def load(path: str) -> dict:
    with open(path, encoding="utf-8") as handle:
        return json.load(handle)


def _format(value, unit: str) -> str:
    if value is None:
        return "-"
    if unit == "%":
        return f"{float(value):.2%}"
    if isinstance(value, float):
        return f"{value:.2f}"
    return f"{value}"


def _delta(old, new, unit: str) -> str:
    if old is None or new is None:
        return ""
    try:
        diff = float(new) - float(old)
    except (TypeError, ValueError):
        return ""
    if unit == "%":
        return f"{diff:+.2%}"
    if isinstance(new, float) or isinstance(old, float):
        return f"{diff:+.2f}"
    return f"{int(diff):+d}"


def _arrow(old, new, higher_is_better: bool) -> str:
    if old is None or new is None:
        return ""
    try:
        diff = float(new) - float(old)
    except (TypeError, ValueError):
        return ""
    if abs(diff) < 1e-9:
        return "="
    improved = diff > 0 if higher_is_better else diff < 0
    return "tốt hơn" if improved else "tệ hơn"


def _section_table(title: str, old: dict, new: dict) -> list[str]:
    lines = [f"### {title}", "", "| Nhóm | Cũ | Mới | Chênh |", "|---|---|---|---|"]
    for key in sorted(set(old) | set(new)):
        old_acc = (old.get(key) or {}).get("accuracy")
        new_acc = (new.get(key) or {}).get("accuracy")
        old_n = (old.get(key) or {}).get("n", "-")
        new_n = (new.get(key) or {}).get("n", "-")
        lines.append(
            f"| {key} (n={old_n}→{new_n}) | {_format(old_acc, '%')} "
            f"| {_format(new_acc, '%')} | {_delta(old_acc, new_acc, '%')} |"
        )
    return lines


def _config_diff(old: dict, new: dict) -> list[str]:
    old_config = old.get("config") or {}
    new_config = new.get("config") or {}
    changed = [
        key
        for key in sorted(set(old_config) | set(new_config))
        if old_config.get(key) != new_config.get(key)
    ]
    if not changed:
        return ["Cấu hình giống nhau."]
    lines = ["Cấu hình thay đổi:", ""]
    for key in changed:
        lines.append(f"- `{key}`: {old_config.get(key)!r} → {new_config.get(key)!r}")
    return lines


def main() -> None:
    setup_utf8()
    parser = argparse.ArgumentParser(description="So sánh hai report eval")
    parser.add_argument("old", help="Report cũ (JSON)")
    parser.add_argument("new", help="Report mới (JSON)")
    parser.add_argument("--markdown", type=str, default="", help="Ghi kết quả ra file .md")
    args = parser.parse_args()

    old = load(args.old)
    new = load(args.new)

    lines = [
        "# So sánh report eval",
        "",
        f"- Cũ: `{Path(args.old).name}` (commit {old.get('git_commit', '?')},"
        f" prompt {old.get('prompt_version', '?')})",
        f"- Mới: `{Path(args.new).name}` (commit {new.get('git_commit', '?')},"
        f" prompt {new.get('prompt_version', '?')})",
        "",
        "## Chỉ số chung",
        "",
        "| Chỉ số | Cũ | Mới | Chênh | Đánh giá |",
        "|---|---|---|---|---|",
    ]
    for key, label, unit, higher_is_better in METRICS:
        old_value = old.get(key)
        new_value = new.get(key)
        lines.append(
            f"| {label} | {_format(old_value, unit)} | {_format(new_value, unit)}"
            f" | {_delta(old_value, new_value, unit)}"
            f" | {_arrow(old_value, new_value, higher_is_better)} |"
        )

    old_verification = old.get("verification") or {}
    new_verification = new.get("verification") or {}
    lines.extend(
        [
            "",
            "## Kiểm chứng",
            "",
            "| Chỉ số | Cũ | Mới |",
            "|---|---|---|",
            f"| verified | {_format(old_verification.get('verified_rate'), '%')}"
            f" | {_format(new_verification.get('verified_rate'), '%')} |",
            f"| failed | {old_verification.get('failed', '-')}"
            f" | {new_verification.get('failed', '-')} |",
            f"| false negative thô | {old_verification.get('raw_false_negatives', '-')}"
            f" | {new_verification.get('raw_false_negatives', '-')} |",
            "",
        ]
    )
    lines.extend(_section_table("Theo Level", old.get("by_level") or {}, new.get("by_level") or {}))
    lines.append("")
    lines.extend(
        _section_table(
            "Theo độ khó",
            old.get("by_difficulty") or {},
            new.get("by_difficulty") or {},
        )
    )
    lines.extend(["", "## " + "Cấu hình", ""])
    lines.extend(_config_diff(old, new))

    text = "\n".join(lines)
    print(text)
    if args.markdown:
        Path(args.markdown).write_text(text + "\n", encoding="utf-8")
        print(f"\nĐã ghi: {args.markdown}")


if __name__ == "__main__":
    main()
