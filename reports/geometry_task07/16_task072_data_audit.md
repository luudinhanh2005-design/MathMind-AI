# 16 — Data & Source Audit (TASK 07.2)

## 1. Scope
Audit nguồn dữ liệu và artifact để chọn run chính thức cho phân tích lỗi TASK 07.2. Không chạy lại benchmark 100 câu, không thay đổi model/prompt/dataset/evaluator/reference.

## 2. Artifacts đã kiểm tra

| Artifact | Trạng thái | Dùng cho TASK 07.2 | Ghi chú |
|---|---|---|---|
| `reports/geometry_task04/03_error_distribution.md` | Có | Tham chiếu lịch sử | Heuristic, không có solver-trace per-question; dữ liệu cũ TASK 03 |
| `reports/geometry_task05/04_evaluator_audit.md` | Có | Có | Chứng minh fix `\mbox{}`/unit; cảnh báo false-negative `%` còn tồn tại |
| `data/evaluation/runs/task06_trace_norag_nocache_20261208/predictions.csv` | Có, đủ 100 dòng | **Run chính thức** | Có question/reference/prediction/answer/evaluator/verdict/trace |
| `data/evaluation/runs/task06_trace_norag_nocache_20261208/manifest.json` | Có | Có | Model, dataset hash, config, prompt hash |
| `data/evaluation/runs/task06_trace_norag_nocache_20261208/report.json` | Có | Có | Accuracy 36%, 59 FAIL, 5 UNPARSEABLE |
| `reports/geometry_task06/` (trace/summary/csv) | Có | Có | Đối chiếu UNSUPPORTED/solver |
| `reports/geometry_task07/08_unsupported_taxonomy.csv`, `09`, `10` | Có | Có | Đếm lại UNSUPPORTED = 69 |
| TASK 07.1 runs (`task071_repeat01/02/03_20261208`) | Có, 20 câu | Chỉ stability | Khác sampling/cấu hình; không dùng làm error benchmark |
| TASK 07.2 runs (`task072_greedy_*`, `task072_cpu_*`) | Có/một phần | Chỉ stability | 20 câu subset; CPU repeat03 incomplete |

## 3. Run chính thức được chọn

| Trường | Giá trị |
|---|---|
| Run ID | `task06_trace_norag_nocache_20261208` |
| Dataset | `data/evaluation/rag_eval_geometry.csv` |
| Dataset SHA256 | `37f24dc5a7bf278b125152a3734e412868913fe04066fb2b227bd803f11b5c1f` |
| Số câu | 100 (ID unique 100, range 2957–3434) |
| Verdict | PASS 36 / FAIL 59 / UNPARSEABLE 5 |
| Accuracy | 36.0% |
| Model | `Qwen3-4B-math-v5-merged-Q4_K_M.gguf` |
| Model SHA256 (manifest) | `cbae94b49845e2cb3c38c17862b3626d33812e1a95091816a1bd805ae44ca9f3` |
| Model size bytes (manifest/file) | 2,497,280,576 |
| Evaluator | `answer_equivalence.py` hiện tại (SHA256 `95b424a1...`) |
| Prompt version | `c9df9fa1` (manifest) |
| Prompt hash (file hiện tại) | `d0156778...` |
| Git commit (manifest) | `unknown` (lưu ý audit) |
| Config nổi bật | local GGUF, no-RAG, no-cache, `geometry_solver_enabled` theo config, max context 12288, local max new tokens 1536 |

**Lý do chọn:** đây là run 100 câu gần nhất có đủ `question/reference/prediction/answer/evaluator_detail/geometry_trace`, khớp benchmark 100 câu và model identity đã xác minh. TASK 04/05 là audit cũ hoặc evaluator-focused; TASK 07.1/07.2 chỉ là 20-câu stability.

## 4. Kiểm tra toàn vẹn dữ liệu

- 100/100 prediction rows có `question` và `reference` không rỗng.
- 100/100 IDs khớp tập ID của `rag_eval_geometry.csv`.
- Question/reference trong predictions khớp dataset sau chuẩn hoá khoảng trắng/số nguyên (`.0` artifact) — không có mismatch nội dung.
- 64/64 câu non-PASS có model output, extracted answer, evaluator verdict, trace field.
- 2 câu có evaluator false negative được phát hiện bằng so sánh thủ công: `3005` (`75%` vs `75`), `3434` (`50%` vs `50`). Đây là lỗi hệ thống/evaluator normalization, không phải lỗi toán của model.

## 5. Hạn chế dữ liệu

- Không có ảnh render diagram trong artifact; các câu `has_diagram=True` được gắn nhãn dựa trên question + model output + trace, confidence có thể là MEDIUM.
- TASK 06 manifest không ghi sampling request đầy đủ như TASK 07.2 (trước khi harden manifest).
- `correct_method` là suy luận toán học từ đề/đáp án tham chiếu, không phải lời giải chính thức được chứng minh hình thức.
- Không trộn TASK 07.1/07.2 (20 câu, sampling khác) vào bộ lỗi TASK 06.

## 6. Kết luận
Dữ liệu đủ để xây dựng Error Dataset cho 64 câu FAIL/UNPARSEABLE của run TASK 06. Các giới hạn được ghi rõ trong dataset (`confidence`, `evidence_source`) và quality report.