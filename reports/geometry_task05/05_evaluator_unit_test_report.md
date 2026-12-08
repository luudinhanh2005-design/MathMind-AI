# 05 — Evaluator Unit Test Report

## Test mới (TASK 05)
File: `tests/test_answer_equivalence_task05.py`

| Test | Mục đích | Kết quả |
|---|---|---|
| `test_mbox_unit_equivalent_to_text_unit` | Tái hiện bug 3254 (`\mbox` vs `\text`) | PASS |
| `test_mbox_cm2` | Đơn vị diện tích với mbox | PASS |
| `test_mbox_does_not_make_wrong_answer_pass` | Không nới lỏng sai | PASS |
| `test_sqrt_fraction_unparseable_is_not_pass` | Case sqrt sai không được PASS | PASS |
| `test_refusal_not_pass` | Refusal không được PASS | PASS |
| `test_formula_not_pass` | Công thức biến không được PASS | PASS |

## Regression tests đã chạy
Command:
```powershell
$env:PYTHONPATH='E:\MathMind-AI'; .\.venv\Scripts\python.exe -m pytest tests/test_answer_equivalence_task05.py tests/test_answer_equivalence.py tests/test_math_utils.py tests/test_geometry_parser.py tests/test_geometry_solver.py tests/test_geometry_verifier.py tests/test_geometry_target_routing.py tests/test_geometry_integration.py tests/test_geometry_verify.py tests/test_solver_first.py tests/test_v2_answer_evaluator.py tests/test_v2_math_tools.py tests/test_v2_orchestration.py tests/test_v2_cloud_fallback.py tests/test_rag_context_budget.py tests/test_pipeline.py -q
```

Kết quả: **163 passed, exit code 0** (xem `reports/geometry_task05/_pytest.txt`).

## Ghi chú
- Chưa chạy full test suite toàn repo (một số test có thể cần env/service); đã chạy tập liên quan geometry/evaluator/pipeline/orchestration/cloud fallback.
