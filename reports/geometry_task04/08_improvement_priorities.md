# 08 — Improvement Priorities (P0/P1/P2)

## Nguyên tắc
- Không tối ưu giả tạo bằng cách sửa evaluator để biến UNPARSEABLE/FAIL thành PASS sai.
- Mỗi đề xuất phải có bằng chứng từ run và cách đo.

## P0 — Độ ưu tiên cao (rủi ro thấp / đo được ngay)

### P0-1. Chuẩn hóa evaluator cho unit/LaTeX tương đương đã thấy
- **Vấn đề:** id 3254 UNPARSEABLE vì ref `144 \mbox{ m}^3` không parse được, trong khi pred `144\text{ m}^3` parse được. Đây là false-UNPARSEABLE kiểu evaluator/dataset-format.
- **Bằng chứng:** `05_unparseable_analysis.md` (id 3254), report detail.
- **File:** `answer_equivalence.py` / evaluator normalization.
- **Rủi ro:** thấp nếu chỉ thêm normalize `\mbox`/`\text` unit.
- **Đo:** unit test các case 3254 + rerun evaluator offline trên predictions cũ.

### P0-2. Kiểm tra 5 UNPARSEABLE "sqrt/phân số có vẻ parseable"
- **Vấn đề:** ids 3058,3114,3218,3188,3142 bị UNPARSEABLE dù biểu thức nhìn parseable.
- **Bằng chứng:** Phase 4 dump.
- **File:** `answer_equivalence.py`.
- **Cách làm:** viết test với đúng các chuỗi; nếu fail parse -> sửa parser; nếu parse được nhưng không equivalent -> giữ UNPARSEABLE/FAIL đúng.
- **Rủi ro:** trung bình (thay đổi evaluator).
- **Đo:** tests + rerun scoring trên predictions.jsonl/csv hiện có (không rerun model).

### P0-3. Thêm log solver-per-question vào benchmark/pipeline
- **Vấn đề:** không biết geometry solver có kích hoạt không.
- **Bằng chứng:** Phase 1/6 (INSUFFICIENT_EVIDENCE).
- **File:** `rag_pipeline.py` / `evaluate_rag.py` (chỉ thêm log field, không đổi quyết định).
- **Rủi ro:** thấp.
- **Đo:** benchmark mới có cột `geometry_solver_status/method/reference_injected`.

### P0-4. Ổn định benchmark (nondeterminism control)
- **Vấn đề:** 6 regressed / 8 improved giữa 2 run cùng model.
- **Bằng chứng:** Phase 3.
- **Hành động:** cố định temperature=0 (nếu chưa), seed/cấu hình llama.cpp deterministic; ghi đầy đủ config generation vào report.
- **Rủi ro:** thấp.
- **Đo:** chạy 2 lần liên tiếp, delta PASS <= ngưỡng nhỏ.

## P1 — Trung hạn

### P1-1. Prompt ép đáp án cuối chuẩn
- **Vấn đề:** model trả công thức (`\pi r^2`), từ chối ("Không thể xác định..."), LaTeX hỏng.
- **Bằng chứng:** ids 3211,3190,3082,3268,3037,3330,3140.
- **File:** `prompts.py`.
- **Rủi ro:** có thể ảnh hưởng verbosity/format.
- **Đo:** giảm UNPARSEABLE do format/refusal.

### P1-2. Mở rộng solver cho các dạng "low-hanging" có dữ kiện số rõ
- **Ứng viên:** solid volume cơ bản, angle sum/triangle angle, circle area/circumference khi đủ tham số.
- **Bằng chứng:** solid 0/6 (heuristic), angle/triangle yếu.
- **Điều kiện:** chỉ kích hoạt khi parse+target+verification chắc chắn; phải có log.
- **Rủi ro:** false positive nếu parse sai.
- **Đo:** số câu solver SOLVED+VERIFIED đúng; không tăng regression.

### P1-3. Cải thiện target_extractor cho góc/độ dài trong câu phức tạp
- **Bằng chứng:** FAIL có dấu hiệu nhầm đại lượng (góc/độ dài).
- **File:** `ai_engine/geometry/target_extractor.py`.
- **Đo:** unit tests + benchmark.

## P2 — Dài hạn / cần dữ liệu

### P2-1. Fine-tune bổ sung dữ liệu hình học tiếng Việt Level 4-5
- **Vấn đề:** Level 5 = 5%, Level 4 = 25%.
- **Bằng chứng:** report by level.
- **Yêu cầu trước khi train:** làm sạch data, định dạng answer, có eval holdout không overlap.
- **Rủi ro:** regression trên dạng khác.

### P2-2. Diagram understanding (Asy/Vision)
- **Vấn đề:** has_diagram accuracy 31.3%.
- **Bằng chứng:** Phase 3/7.
- **Hướng:** tận dụng Asy khi có; hoặc multimodal model; hoặc structured diagram JSON.
- **Rủi ro:** lớn, phụ thuộc dữ liệu.

### P2-3. Evaluator semantic equivalence an toàn hơn
- Chỉ sau P0-2 và có test suite lớn.
