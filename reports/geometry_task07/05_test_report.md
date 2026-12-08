# 05 — Test Report

## Đã chạy
1. `python -m py_compile local_llm.py evaluate_rag.py config.py` (sau patch TASK 07.1) — **PASS**.
2. Targeted pytest:
   `tests/test_answer_equivalence_task05.py tests/test_answer_equivalence.py tests/test_math_utils.py tests/test_geometry_solver.py tests/test_geometry_verifier.py tests/test_pipeline.py tests/test_v2_orchestration.py tests/test_v2_cloud_fallback.py tests/test_rag_context_budget.py -q`
   - **93 passed, 0 failed** (exit code 0). Log: `reports/geometry_task07/_pytest.txt`.

## Kiểm tra thủ công
- `local_llm.generate()` với `LOCAL_SEED=42` trả kết quả bình thường (smoke check).
- 3 repeat runs hoàn tất, có manifest/report/predictions.

## Ghi chú
- Không chạy full pytest toàn repo.
- Không chạy benchmark full 100 câu nhiều lần.
- Thay đổi code chỉ ở benchmark infra/manifest + optional seed passthrough.
