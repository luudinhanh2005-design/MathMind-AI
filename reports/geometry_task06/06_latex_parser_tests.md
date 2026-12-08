# 06 — LaTeX Parser Tests

## Đã chạy
- `tests/test_answer_equivalence_task05.py` — PASS
- `tests/test_answer_equivalence.py` — PASS (trong bộ 163 tests)
- `tests/test_math_utils.py` — PASS

## Kết quả suite liên quan
163 passed, 0 failed (exit code 0). Xem `reports/geometry_task05/_pytest.txt`.

## Test cần bổ sung (đề xuất TASK 07)
- `\tfrac` trong tuple/standalone.
- `\frac{\sqrt{...}}{...}` parse path.
- `\left( ... \right)` tuple normalization.
- Không biến đáp án sai thành PASS khi parse được.
