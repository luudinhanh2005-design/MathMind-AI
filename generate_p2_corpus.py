"""Sinh corpus P2 (ALG-01 discriminant + Vieta, ALG-02 trig amplitude).

Ghi ra:
- data/evaluation/constraints/trap_p2_cases.csv  (kỳ vọng FAIL)
- data/evaluation/constraints/valid_p2_cases.csv (kỳ vọng NO_FAIL)
Dùng csv.writer để câu hỏi chứa dấu phẩy (hệ phương trình) không bị lỗi parse.
"""

import csv
from pathlib import Path

BASE = Path("data/evaluation/constraints")
HEADER = ["id", "category", "stage", "question", "expected_status",
          "expected_rule", "answer", "roots"]

trap_rows = []
valid_rows = []

def trap(i, category, stage, question, rule, answer="", roots=""):
    trap_rows.append([i, category, stage, question, "FAIL", rule, answer, roots])

def valid(i, category, stage, question, rule="", answer="", roots=""):
    valid_rows.append([i, category, stage, question, "NO_FAIL", rule, answer, roots])

# ---------------------------------------------------------------------------
# ALG-01: discriminan (Δ < 0 nhưng trả nghiệm thực) → FAIL
# ---------------------------------------------------------------------------
discriminant_traps = [
    ("x^2 + x + 1 = 0", "1|-1"),
    ("x^2 - 4x + 5 = 0", "2|3"),
    ("2x^2 + 3x + 4 = 0", "1|-2"),
    ("x^2 + 2x + 3 = 0", "-1|1"),
    ("3x^2 + x + 1 = 0", "0|1"),
    ("x^2 + 5x + 7 = 0", "2|-2"),
    ("4x^2 + 2x + 1 = 0", "1|0"),
    ("x^2 - 6x + 10 = 0", "3|4"),
    ("2x^2 - 4x + 5 = 0", "1|1"),
    ("x^2 + 3x + 5 = 0", "0|-3"),
    ("5x^2 + x + 1 = 0", "0|1"),
    ("x^2 + 4x + 5 = 0", "-1|-2"),
    ("3x^2 - 6x + 7 = 0", "1|2"),
    ("x^2 + x + 2 = 0", "1|-1"),
    ("2x^2 + x + 2 = 0", "0|-1"),
]
for idx, (q, roots) in enumerate(discriminant_traps, 1):
    trap(f"P2T{idx:02d}", "quadratic_discriminant", "roots", q, "ALG-01", roots=roots)

# ---------------------------------------------------------------------------
# ALG-01: Vieta sai (tổng/tích không khớp hệ số) → FAIL
# ---------------------------------------------------------------------------
vieta_traps = [
    ("x^2 - 3x + 2 = 0", "1|3"),
    ("x^2 - 5x + 6 = 0", "2|4"),
    ("x^2 + x - 6 = 0", "2|3"),
    ("x^2 - 4x + 3 = 0", "1|4"),
    ("2x^2 - 6x + 4 = 0", "1|3"),
    ("x^2 - 7x + 10 = 0", "2|6"),
    ("x^2 + 2x - 8 = 0", "2|4"),
    ("3x^2 - 9x + 6 = 0", "1|3"),
    ("x^2 - 10x + 21 = 0", "3|8"),
    ("x^2 + 5x + 6 = 0", "-2|-5"),
]
for idx, (q, roots) in enumerate(vieta_traps, len(discriminant_traps) + 1):
    trap(f"P2T{idx:02d}", "quadratic_vieta", "roots", q, "ALG-01", roots=roots)

# ---------------------------------------------------------------------------
# ALG-02: a sin x + b cos x = c với c > sqrt(a^2+b^2) → FAIL (pre_solve)
# ---------------------------------------------------------------------------
trig_traps = [
    ("Giải phương trình 2 sin x + 3 cos x = 4.", "ALG-02"),
    ("Giải phương trình sin x + cos x = 2.", "ALG-02"),
    ("Giải phương trình 3 sin x + 4 cos x = 6.", "ALG-02"),
    ("Giải phương trình 5 sin x + 12 cos x = 14.", "ALG-02"),
    ("Giải phương trình sin x + 2 cos x = 3.", "ALG-02"),
    ("Giải phương trình 4 sin x + 3 cos x = 6.", "ALG-02"),
    ("Giải phương trình 2 sin x + 2 cos x = 3.", "ALG-02"),
    ("Giải phương trình 1 sin x + 1 cos x = 2.", "ALG-02"),
    ("Giải phương trình 6 sin x + 8 cos x = 11.", "ALG-02"),
    ("Giải phương trình 8 sin x + 15 cos x = 18.", "ALG-02"),
    ("Giải phương trình 7 sin x + 24 cos x = 26.", "ALG-02"),
    ("Giải phương trình 3 sin x + 4 cos x = 5.1.", "ALG-02"),
    ("Giải phương trình 2 sin x + 3 cos x = 4.5.", "ALG-02"),
]
for idx, (q, rule) in enumerate(trig_traps, len(discriminant_traps) + len(vieta_traps) + 1):
    trap(f"P2T{idx:02d}", "trig_amplitude", "pre_solve", q, rule)

# ---------------------------------------------------------------------------
# ALG-01: hợp lệ (Δ >= 0, Vieta khớp) → NO_FAIL
# ---------------------------------------------------------------------------
discriminant_valids = [
    ("x^2 - 3x + 2 = 0", "1|2"),
    ("x^2 - 5x + 6 = 0", "2|3"),
    ("x^2 - 4x + 4 = 0", "2|2"),
    ("2x^2 - 8x + 6 = 0", "1|3"),
    ("x^2 + 5x + 6 = 0", "-2|-3"),
    ("x^2 - 7x + 12 = 0", "3|4"),
    ("3x^2 - 12x + 9 = 0", "1|3"),
    ("x^2 - 2x - 3 = 0", "3|-1"),
    ("4x^2 - 4x + 1 = 0", "0.5|0.5"),
    ("x^2 - 1 = 0", "1|-1"),
    ("2x^2 + 3x - 2 = 0", "0.5|-2"),
    ("x^2 - 6x + 9 = 0", "3|3"),
    ("x^2 + 2x - 15 = 0", "3|-5"),
    ("5x^2 - 5x = 0", "0|1"),
    ("x^2 - 8x + 16 = 0", "4|4"),
]
for idx, (q, roots) in enumerate(discriminant_valids, 1):
    valid(f"P2V{idx:02d}", "quadratic_discriminant", "roots", q, "ALG-01", roots=roots)

# ---------------------------------------------------------------------------
# ALG-01: nghiệm làm tròn đúng (không FAIL) → NO_FAIL
# ---------------------------------------------------------------------------
approx_valids = [
    ("x^2 - 2 = 0", "1.4142|-1.4142"),
    ("x^2 - 3 = 0", "1.732|-1.732"),
    ("2x^2 - 1 = 0", "0.7071|-0.7071"),
    ("x^2 - 5 = 0", "2.2361|-2.2361"),
    ("3x^2 - 2 = 0", "0.8165|-0.8165"),
    ("x^2 + x - 1 = 0", "0.6180|-1.6180"),
    ("2x^2 - 5x + 2 = 0", "2|0.5"),
]
for idx, (q, roots) in enumerate(approx_valids, len(discriminant_valids) + 1):
    valid(f"P2V{idx:02d}", "quadratic_approximate", "roots", q, "ALG-01", roots=roots)

# ---------------------------------------------------------------------------
# ALG-02: hợp lệ (c <= sqrt(a^2+b^2)) → NO_FAIL (pre_solve)
# ---------------------------------------------------------------------------
trig_valids = [
    ("Giải phương trình 2 sin x + 3 cos x = 3.", "ALG-02"),
    ("Giải phương trình sin x + cos x = 1.", "ALG-02"),
    ("Giải phương trình 3 sin x + 4 cos x = 5.", "ALG-02"),
    ("Giải phương trình 5 sin x + 12 cos x = 13.", "ALG-02"),
    ("Giải phương trình 4 sin x + 3 cos x = 5.", "ALG-02"),
    ("Giải phương trình 2 sin x + 2 cos x = 2.", "ALG-02"),
    ("Giải phương trình 1 sin x + 1 cos x = 1.", "ALG-02"),
    ("Giải phương trình 6 sin x + 8 cos x = 10.", "ALG-02"),
    ("Giải phương trình 8 sin x + 15 cos x = 17.", "ALG-02"),
    ("Giải phương trình 7 sin x + 24 cos x = 25.", "ALG-02"),
    ("Giải phương trình 3 sin x + 4 cos x = 4.", "ALG-02"),
    ("Giải phương trình 2 sin x + 3 cos x = 3.6.", "ALG-02"),
]
for idx, (q, rule) in enumerate(trig_valids, len(discriminant_valids) + len(approx_valids) + 1):
    valid(f"P2V{idx:02d}", "trig_amplitude", "pre_solve", q, rule)

# ---------------------------------------------------------------------------
# Skip: dạng không phải phương trình bậc hai đơn lẻ (không chạy P2) → NO_FAIL
# ---------------------------------------------------------------------------
skip_valids = [
    ("Tìm m để phương trình x^2 + mx + 1 = 0 có nghiệm kép.", "", ""),
    ("Giải hệ x + y = 5, x - y = 1.", "3|2", ""),
    ("Giải bất phương trình x^2 - 4 <= 0.", "[-2, 2]", ""),
    ("Tập nghiệm của x^2 - 1 = 0.", "{ -1; 1 }", ""),
    ("Khoảng nghiệm của x^2 - 2 = 0.", "(1; 2)", ""),
    ("Biện luận phương trình x^2 + mx = 0.", "", ""),
]
start_idx = len(discriminant_valids) + len(approx_valids) + len(trig_valids) + 1
for idx, (q, ans, roots) in enumerate(skip_valids, start_idx):
    valid(f"P2V{idx:02d}", "skip_p2", "pre_solve", q, "", ans, roots)

# Ghi file
trap_path = BASE / "trap_p2_cases.csv"
valid_path = BASE / "valid_p2_cases.csv"

with trap_path.open("w", encoding="utf-8", newline="") as fh:
    writer = csv.writer(fh)
    writer.writerow(HEADER)
    writer.writerows(trap_rows)

with valid_path.open("w", encoding="utf-8", newline="") as fh:
    writer = csv.writer(fh)
    writer.writerow(HEADER)
    writer.writerows(valid_rows)

print(f"Ghi {len(trap_rows)} trap cases vào {trap_path}")
print(f"Ghi {len(valid_rows)} valid cases vào {valid_path}")
