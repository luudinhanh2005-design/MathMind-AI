# 09 — Regression Test Report

## Môi trường
- Python: 3.12.10 (.venv)
- OS: Windows (win32)
- PYTHONPATH=E:\MathMind-AI

## Tests chạy
### 1) Evaluator + Geometry + Solver + Pipeline + V2 orchestration/fallback (focused)
`tests/test_answer_equivalence_task05.py tests/test_answer_equivalence.py tests/test_math_utils.py tests/test_geometry_parser.py tests/test_geometry_solver.py tests/test_geometry_verifier.py tests/test_geometry_target_routing.py tests/test_geometry_integration.py tests/test_geometry_verify.py tests/test_solver_first.py tests/test_v2_answer_evaluator.py tests/test_v2_math_tools.py tests/test_v2_orchestration.py tests/test_v2_cloud_fallback.py tests/test_rag_context_budget.py tests/test_pipeline.py`

- Kết quả: **163 passed, 0 failed, exit code 0**
- Log: `reports/geometry_task05/_pytest.txt`

## Regression liên quan thay đổi TASK 05
- `answer_equivalence.py`: thêm `mbox` vào `_LATEX_UNIT_RE` (bug fix có test). Không thay đổi logic so sánh toán học.
- `rag_pipeline.py`: thêm `geometry_trace` (observability only, không đổi điều kiện promote).
- `evaluate_rag.py`: thêm cột `geometry_trace` + `manifest.json` (instrumentation only).

## Không chạy / giới hạn
- Không chạy full suite toàn bộ tests (chi phí/thời gian). 
- Không chạy benchmark 100 câu mới trong TASK 05.
- Các test cần service/network ngoài local không được chọn.

## Baseline test failures trước TASK 05
- Không quan sát baseline failure trong tập test đã chạy (163 passed).
