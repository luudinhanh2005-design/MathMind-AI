# Initial Codebase Audit — Geometry Solver & Geometry Verifier (TASK 02)

## 1. Cấu trúc module hiện tại liên quan đến Hình học & Giải toán

Qua kiểm tra trực tiếp codebase tại `D:\MathMind-AI`:

| Thành phần | Đường dẫn thực tế | Vai trò hiện tại |
|---|---|---|
| LangGraph Orchestrator | `ai_engine/orchestration/graph.py` | Điều phối 10 node: `prepare → rag_retrieval → math_tools → local_solve → evaluate_local → (retry_local → evaluate_retry) → (cloud_fallback) → verify → format`. |
| Orchestration State | `ai_engine/orchestration/state.py` | `MathState` (TypedDict) lưu input, `question_type`, `geometry_3d`, `tool_result`, `local_payload`, `local_verification`, `local_evaluation`, `cloud_*`, `timings`. |
| Orchestration Nodes | `ai_engine/orchestration/nodes.py` | Cài đặt `Nodes`: `prepare`, `retrieve`, `math_tools`, `local_solve`, `evaluate_local`, `retry_local`, `evaluate_retry`, `cloud_fallback`, `verify`, `format_response`. |
| Question Classifier & Routing | `ai_engine/orchestration/conditions.py` | `analyze_question()` phân loại `question_type` (`geometry`, `graph`, `calculus`, `probability`, `number_theory`, `algebra`, `general`) và cờ `geometry_3d`. |
| Math Tools (V2) | `ai_engine/math_tools/engine.py` | Chạy tuần tự `solve_combinatorics`, `solve_number_theory`, `solve_limit`, `solve_integral`, `solve_derivative`, `solve_graph`, `solve_algebra`. **Chưa có tool hình học.** |
| Answer Evaluator (V2) | `ai_engine/verification/answer_evaluator.py` | Đánh giá kết quả local/cloud (`PASS`, `NEED_RETRY`, `NEED_CLOUD_FALLBACK`, `FAILED`) dựa trên SymPy verifier, `answer_linter`, số bước, và đối chiếu `tool_result`. |
| Step Builder (V2) | `ai_engine/steps/geometry.py`, `ai_engine/steps/quadratic.py`, `ai_engine/steps/builder.py` | `steps/geometry.py` hỗ trợ trình bày từng bước cho một số bài cơ bản (hình tròn, hình chữ nhật/vuông, tam giác vuông đơn giản). |
| Legacy Solver-First | `solver_first.py` | `try_solve()` chỉ xử lý `derivative`, `simplify`, `system`, `inequality`, `single_equation` (đại số/giải tích). Solver hình học cũ đã bị loại bỏ (ghi chú ở dòng 332-335). |
| SymPy Verifier | `verifier.py` | `verify_answer()` kiểm chứng phương trình/hệ/bất phương trình và gọi `_verify_geometry()` (dòng 1361). |
| Geometry Verifier (cơ bản) | `geometry_verify.py` | `supports()` và `expected_value()` chỉ hỗ trợ: hình tròn (S/C), hình chữ nhật/vuông (S/C), tam giác (đáy+cao, Heron, chu vi, Pythagoras), khoảng cách 2 điểm có tọa độ, tổng góc đa giác. Không bao giờ trả `failed` (chỉ `verified` hoặc `unverified`). |
| Vẽ hình 2D | `geometry.py`, `geometry_pipeline.py` | Sinh JSON spec từ LLM, giải ràng buộc tọa độ và render ảnh PNG bằng matplotlib. Không giải toán tìm đáp án. |
| RAG Pipeline | `rag_pipeline.py` | `RAGPipeline.answer()` nhận `prefetched_tool_result`, `prefetched_documents`, gọi LLM qua `router.py`, chạy `verify_answer()`, và 1 vòng repair nếu `failed`. |
| Benchmark & Evaluator | `evaluate_rag.py`, `answer_equivalence.py`, `data/evaluation/rag_eval_geometry.csv` | Bộ benchmark 100 câu hình học (20 câu mỗi Level 1–5; 29 câu có `has_diagram=True` và `[asy]...[/asy]` trong `problem_original`). |

## 2. Module có thể tái sử dụng

1. **`ai_engine/orchestration/` (`graph.py`, `nodes.py`, `state.py`, `conditions.py`)**: Đã có sẵn `question_type == "geometry"`, node `math_tools`, `verify`, `evaluate_local`, và cơ chế `_is_tool_reference()` truyền kết quả tất định vào prompt của Qwen3-4B.
2. **`rag_pipeline.py`**: Đã hỗ trợ `prefetched_tool_result` (dòng 574-582) để đưa kết quả tất định vào context cho LLM giải thích tự nhiên.
3. **`answer_equivalence.py` & `math_utils.py`**: Dùng để so sánh biểu thức toán học tương đương (Symbolic + Numeric + góc độ) khi đối chiếu kết quả Solver và LLM.
4. **`geometry_verify.py`**: Giữ nguyên làm lớp tương thích ngược cho `verifier.py` và bộ test `tests/test_geometry_verify.py` hiện có.
5. **`ai_engine/llm/cloud_fallback.py` & `ai_engine/settings.py`**: Đảm bảo tuân thủ chính sách `local_only` / `cloud_fallback_enabled` hiện hành.

## 3. Các lỗ hổng / Chức năng còn thiếu

1. **Chưa có Geometry Parser**: Không có bộ phân tích đề toán hình học tiếng Việt thành cấu trúc `objects`, `givens`, `relations`, `targets`, không phát hiện dữ kiện thiếu hoặc mâu thuẫn.
2. **Chưa có Asy Parser**: 29 câu trong `rag_eval_geometry.csv` có mã `[asy]` ở `problem_original`, nhưng chưa được trích xuất sang Geometry JSON.
3. **Chưa có Geometry Solver độc lập**: `ai_engine/math_tools/engine.py` và `solver_first.py` đều bỏ qua hình học. Hiện không có solver cho tứ giác (bình hành, thoi, thang), đường tròn (dây cung, góc nội tiếp, góc ở tâm, tiếp tuyến), đa giác đều, hình học tọa độ đầy đủ, hình học không gian (lập phương, hộp chữ nhật, lăng trụ, chóp, trụ, nón, cầu), và suy luận nhiều bước.
4. **Geometry Verifier còn sơ khai**: `geometry_verify.py` chưa kiểm tra công thức, chưa kiểm tra phép tính từng bước, chưa kiểm tra tính nhất quán hình học (tổng 3 góc = 180°, đường kính = 2R, bất đẳng thức tam giác, Pythagoras), chưa có 5 trạng thái (`VERIFIED`, `FAILED`, `UNVERIFIED`, `INSUFFICIENT_DATA`, `UNSUPPORTED`), và chưa đối chiếu độc lập giữa Solver và Qwen3-4B.

## 4. Quy trình giải toán hiện tại & Điểm tích hợp

Luồng hiện tại trong `ai_engine/orchestration/graph.py`:
`prepare` → `rag_retrieval` → `math_tools` → `local_solve` → `evaluate_local` → (`retry_local` → `evaluate_retry`) → (`cloud_fallback`) → `verify` → `format`.

**Điểm tích hợp phù hợp:**
- **Node `math_tools` (`ai_engine/orchestration/nodes.py`)**: Khi `state["question_type"] == "geometry"`, gọi `GeometryParser` → `GeometrySolver` → `GeometryVerifier` (không chạy `solver_first.try_solve()`). Nếu Solver giải được và Verifier xác nhận `VERIFIED`, gắn vào `tool_result` (với `certain=True`) để Qwen3-4B sử dụng làm tham chiếu tất định. Nếu `UNSUPPORTED` hoặc `INSUFFICIENT_DATA`, để Qwen3-4B tự giải như bình thường.
- **Node `verify` (`ai_engine/orchestration/nodes.py`)**: Khi `question_type == "geometry"`, dùng `GeometryVerifier` đối chiếu độc lập câu trả lời của Qwen3-4B với kết quả Solver (nếu có) và kiểm tra tính nhất quán hình học/phép tính.
- **Node `format_response`**: Giữ nguyên API contract của `SolveResponse`, bổ sung metadata vào `orchestration.geometry` nếu có.

## 5. Rủi ro khi thay đổi & Biện pháp kiểm soát

| Rủi ro | Biện pháp kiểm soát |
|---|---|
| Làm hỏng đại số / giải tích (`solver_first.py`, `math_tools/engine.py`) | Chỉ kích hoạt Geometry Engine khi `question_type == "geometry"` hoặc có dấu hiệu hình học rõ ràng; giữ nguyên toàn bộ các hàm trong `solver_first.py` và chạy regression test. |
| False positive/negative khi parser hiểu nhầm đề | Nguyên tắc an toàn: thiếu dữ kiện trả `INSUFFICIENT_DATA`, dạng chưa hỗ trợ trả `UNSUPPORTED`, không tự bịa dữ kiện. |
| Thực thi mã `[asy]` không an toàn | Tuyệt đối không dùng `eval`/`exec` trên Asy code; chỉ phân tích tĩnh các cú pháp đã định nghĩa. |
| Thay đổi cấu hình RAG / Cloud / Model | Không sửa `rag_pipeline` mặc định, không bật RAG cho geometry, không gọi Cloud API khi cấu hình không cho phép, không đổi model GGUF/tokenizer. |

## 6. Kế hoạch triển khai

1. **Phase 2**: Thiết kế package `ai_engine/geometry/` và schema chuẩn (`reports/geometry_solver/architecture.md`).
2. **Phase 3**: Xây dựng `asy_parser.py` và `parser.py` + unit tests.
3. **Phase 4**: Xây dựng modular `solvers/` (Triangle, Quadrilateral, Circle, Polygon, Coordinate, Solid, Multi-step) + unit tests.
4. **Phase 5**: Xây dựng `verifier.py` (kiểm tra công thức, phép tính SymPy, nhất quán hình học, đối chiếu độc lập) + unit tests.
5. **Phase 6**: Tích hợp vào `ai_engine/orchestration/` (`state.py`, `nodes.py`) + integration tests.
6. **Phase 7**: Chạy regression tests toàn hệ thống (`pytest`).
7. **Phase 8**: Chạy benchmark `data/evaluation/rag_eval_geometry.csv` ở chế độ No-RAG và so sánh với baseline `v5_clean_norag_20261207` (34%).
8. **Phase 9**: Hoàn thiện toàn bộ báo cáo trong `reports/geometry_solver/`.
