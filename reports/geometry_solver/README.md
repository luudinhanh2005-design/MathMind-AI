# Geometry Engine — MathMind-AI V2 (TASK 02 Handover)

## 1. Tổng hợp file đã tạo và chỉnh sửa

### Mã nguồn mới (`ai_engine/geometry/`)
- `ai_engine/geometry/__init__.py` — Public API (`parse`, `solve`, `verify`, `parse_asy`).
- `ai_engine/geometry/schemas.py` — `GeometryProblem`, `GeometrySolution`, `GeometryVerificationResult`, `DiagramData` và 5 trạng thái chuẩn (`VERIFIED`, `FAILED`, `UNVERIFIED`, `INSUFFICIENT_DATA`, `UNSUPPORTED`).
- `ai_engine/geometry/asy_parser.py` — Static Asy parser an toàn (không `eval`/`exec`).
- `ai_engine/geometry/parser.py` — Vietnamese Geometry Parser (nhận diện đối tượng, quan hệ, đơn vị, thiếu/mâu thuẫn dữ kiện).
- `ai_engine/geometry/verifier.py` — Geometry Verifier (kiểm tra công thức, SymPy calculation check, nhất quán hình học, đối chiếu độc lập Solver vs Qwen3-4B).
- `ai_engine/geometry/solvers/` — `base.py`, `triangle.py`, `quadrilateral.py`, `circle.py`, `polygon.py`, `coordinate.py`, `solid.py`, `multistep.py`.

### Tích hợp vào hệ thống hiện tại
- `ai_engine/orchestration/state.py` — Thêm `geometry_problem`, `geometry_solution`, `geometry_verification` vào `MathState`.
- `ai_engine/orchestration/nodes.py` — Tích hợp `GeometryParser` → `GeometrySolver` → `GeometryVerifier` vào node `math_tools` (khi `question_type == "geometry"`) và đối chiếu độc lập tại node `verify`.
- `rag_pipeline.py` — Tích hợp Geometry Engine vào nhánh `mode == "solve"` khi `question_type == "geometry"` để `evaluate_rag.py` và CLI dùng chung với LangGraph V2.

### Unit & Integration Tests
- `tests/test_geometry_parser.py`
- `tests/test_geometry_solver.py`
- `tests/test_geometry_verifier.py`
- `tests/test_geometry_integration.py`

### Báo cáo (`reports/geometry_solver/`)
- `initial_audit.md`, `architecture.md`, `parser_report.md`, `solver_report.md`, `verifier_report.md`, `asy_parser_report.md`, `test_report.md`, `benchmark_comparison.md`, `limitations.md`, `README.md`.

## 2. Hướng dẫn chạy Test

```powershell
$env:PYTHONPATH="D:\MathMind-AI;D:\MathMind-AI\backend"
$env:RUN_LOG_ENABLED="0"
.\.venv\Scripts\python.exe -m pytest tests/test_geometry_parser.py tests/test_geometry_solver.py tests/test_geometry_verifier.py tests/test_geometry_integration.py tests/test_geometry_verify.py tests/test_v2_math_tools.py tests/test_v2_orchestration.py tests/test_v2_answer_evaluator.py tests/test_solver_first.py tests/test_verifier.py tests/test_math_tools_regression.py -q
```

## 3. Hướng dẫn chạy Benchmark No-RAG

```powershell
$env:PYTHONPATH="D:\MathMind-AI;D:\MathMind-AI\backend"
$env:RUN_LOG_ENABLED="0"
.\.venv\Scripts\python.exe evaluate_rag.py --eval-csv data/evaluation/rag_eval_geometry.csv --no-rag --no-cache --limit 0 --provider local --run-id v5_geometry_solver_norag
```

## 4. Checklist điều kiện hoàn thành (TASK 02)

- [x] Đã audit codebase trước khi triển khai (`reports/geometry_solver/initial_audit.md`).
- [x] Geometry Parser có interface rõ ràng (`ai_engine/geometry/parser.py`).
- [x] Geometry Solver hỗ trợ các dạng toán đã công bố (`ai_engine/geometry/solvers/`).
- [x] Geometry Verifier có 5 trạng thái xác minh rõ ràng (`ai_engine/geometry/verifier.py`).
- [x] Có xử lý dữ kiện thiếu và mâu thuẫn (`INSUFFICIENT_DATA`, `CONTRADICTORY`).
- [x] Có giới hạn thời gian và số bước suy luận (`SolverBudget(max_steps=20, timeout_s=2.0)`).
- [x] Có unit test và integration test (110/110 passed).
- [x] Không làm hỏng các chức năng toán học khác (đại số, giải tích, V2 math tools đều pass).
- [x] Không thay đổi model, GGUF, tokenizer, cấu hình local/cloud hay RAG mặc định.
- [x] Đã chạy benchmark No-RAG 100 câu và so sánh với baseline 34% (`reports/geometry_solver/benchmark_comparison.md`).
