# MATH TOOLS TEST REPORT — MathMind-AI V2

> Thời điểm: 2026-12-03

## 1. Kết quả

- Deterministic math tools eval: **36/36 PASS** (kind dispatch ok 36/36, answer ok 36/36).
- Safety: **3/3** unsafe-input cases blocked.
- Latency mean 27.0 ms, p95 106.96 ms, max 408.52 ms.

## 2. Bug tìm thấy và sửa

- `solve_combinatorics`: pattern `C(...)`/`A(...)` không khớp do lower-case mismatch.
- `solve_number_theory`: regex UCLN không nhận dạng chữ có dấu.
- Sửa `ai_engine/math_tools/engine.py`; regression `tests/test_math_tools_regression.py` PASS.

## 3. Kết luận

- Math tools (SymPy) hoạt động deterministic: 36/36 PASS, an toàn cho unsafe input.

## 4. Hạn chế

- Bộ 36 case là deterministic subset; chưa cover toàn bộ toán học.
