# Improvement Roadmap — Kế hoạch cải thiện MathMind-AI Geometry

Dựa trên audit 100 câu benchmark Qwen3-4B-math-v5 (No-RAG: 34%, RAG: 24%).
Không chạy fine-tuning trong task này. Chỉ đề xuất kế hoạch.

---

## Tóm tắt lỗi chính (No-RAG, 56 câu FAIL)

| Primary category | Số câu | Tỷ lệ |
|---|---:|---:|
| CALCULATION_ERROR | 30 | 53,6% |
| MULTI_STEP_REASONING_ERROR | 12 | 21,4% |
| DIAGRAM_PERCEPTION_ERROR | 4 | 7,1% |
| QUESTION_UNDERSTANDING_ERROR | 3 | 5,4% |
| FORMULA_ERROR | 3 | 5,4% |
| MISSING_KNOWLEDGE | 3 | 5,4% |
| EVALUATOR_FALSE_NEGATIVE | 1 | 1,8% |

Secondary categories (có thể trùng lặp):
- DIAGRAM_PERCEPTION_ERROR: 15 (hiện diện trong nhiều câu)
- MISSING_KNOWLEDGE: 7
- CALCULATION_ERROR: 9
- FORMULA_ERROR: 5
- MULTI_STEP_REASONING_ERROR: 5

**Câu có hình:** 5/29 đúng (17,2%) vs không hình 29/71 (40,8%).

---

## P0 — Cần làm ngay (tác động cao, dễ triển khai)

### P0-1: Sửa evaluator bug (`\mbox{}` vs `\text{}`)
- **File:** `answer_equivalence.py`, `math_utils.py`
- **Mục đích:** ID 3254 (`144 \mbox{ m}^3` vs `144\text{ m}^3`) được đánh là UNPARSEABLE nhưng thực sự đúng. Sửa sẽ làm accuracy tăng từ 34% lên 35%.
- **Cách kiểm thử:** Chạy lại `tests/test_answer_equivalence.py`, kiểm tra ID 3254 chuyển thành PASS.
- **Tiêu chí hoàn thành:** Evaluator nhận diện `\mbox{}` và `\text{}` là đồng nghĩa.
- **Ưu tiên:** P0

### P0-2: Hỗ trợ tuple trong evaluator
- **File:** `answer_equivalence.py` (`_split_top_level_tokens`, `_compare_tokens`)
- **Mục đích:** ID 3140 `((27/8,15/8) vs (2,1.5))` hiện UNPARSEABLE do evaluator không tách tuple.
- **Cách kiểm thử:** Unit test cho tuple so sánh.
- **Tiêu chí hoàn thành:** Evaluator tách được tuple và so sánh từng phần tử.
- **Ưu tiên:** P0

### P0-3: Hỗ trợ phân số lồng căn (`\frac{a\sqrt{b}}{c}`)
- **File:** `answer_equivalence.py`, `math_utils.py`
- **Mục đích:** ID 3114 (`4/3` vs `4√3/3`) hiện UNPARSEABLE. Cần parser xử lý LaTeX phức tạp.
- **Cách kiểm thử:** Unit test cho `\frac{4\sqrt{3}}{3}`.
- **Tiêu chí hoàn thành:** Evaluator parse được phân số có căn thức ở tử.
- **Ưu tiên:** P0

### P0-4: Xử lý ký tự `$` dính trong output
- **File:** `math_utils.py` (`normalize_answer`)
- **Mục đích:** ID 3362 output có ký tự `$` dính làm hỏng biểu thức.
- **Cách kiểm thử:** Test normalize chuỗi có `$` dính.
- **Tiêu chí hoàn thành:** `normalize_answer` loại bỏ ký tự `$` dính.
- **Ưu tiên:** P0

---

## P1 — Cần làm ngay sau (tác động cao, cần code mới)

### P1-1: Xây dựng Geometry Parser (Asy → structured data)
- **File mới:** `geometry_parser.py`
- **Mục đích:** Parse `diagram_code` (Asy) thành dữ liệu cấu trúc (điểm, đoạn thẳng, đường tròn, góc, hình vuông, v.v.).
- **Módulai liên quan:** `geometry.py`, `geometry_verify.py`
- **Cách kiểm thử:** Parse thành công Asy code của 29 câu có hình, trích xuất đúng điểm và đoạn thẳng.
- **Tiêu chí hoàn thành:** Có thể trích xuất ≥ 80% điểm, đoạn thẳng từ Asy code.
- **Ưu tiên:** P1

### P1-2: Xây dựng Geometry Solver (hình học)
- **File:** `solver_first.py` (mở rộng) hoặc `geometry_solver.py` mới
- **Mục đích:** Giải bài toán hình học (diện tích, chu vi, thể tích, góc, tiếp tuyến, v.v.). Hiện `try_solve()` chỉ đại số, 0/100 câu hình học.
- **Módulai liên quan:** `geometry_verify.py`, `geometry_parser.py`
- **Cách kiểm thử:** Giải được các câu đơn giản (diện tích hình tròn, tam giác, hình vuông) từ benchmark.
- **Tiêu chí hoàn thành:** Giải được ≥ 20% câu hình học đơn giản (Level 1–2 không cần hình phức tạp).
- **Ưu tiên:** P1

### P1-3: Mở rộng Geometry Verifier
- **File:** `verifier.py` (`_verify_geometry`), `geometry_verify.py`
- **Mục đích:** Hiện chỉ hỗ trợ 3 dạng (hình tròn, Heron, tổng góc đa giác). Cần thêm: định lý Pythagoras, tam giác đồng dạng, đường tròn tiếp xúc, hình thoi, nón bị cắt.
- **Cách kiểm thử:** `expected_value()` tính được ≥ 20/100 câu benchmark.
- **Tiêu chí hoàn thành:** Verifier hỗ trợ ≥ 10 dạng hình học, ít nhất 20 câu có giá trị kỳ vọng.
- **Ưu tiên:** P1

### P1-4: Cải thiện khả năng đọc đề (question understanding)
- **File:** `prompts.py` (prompt engineering), hoặc module mới
- **Mục đích:** Model hiểu nhầm yêu cầu (3148: trả 132 thay vì 48; 3416: trả 360 thay vì 72; 3243: trả góc thay vì độ dài).
- **Cách kiểm thử:** Prompt mới giúp model trả đúng đại lượng cần tìm.
- **Tiêu chí hoàn� thành:** Giảm lỗi QUESTION_UNDERSTANDING_ERROR từ 3 câu xuống dưới 1 câu.
- **Ưu tiên:** P1

---

## P2 — Cần làm sau (tác động trung bình)

### P2-1: Cải thiện tính toán (SymPy integration)
- **File:** `math_utils.py`, `answer_equivalence.py`
- **Mục đích:** 30/56 lỗi là CALCULATION_ERROR. Dùng SymPy để tính toán chính xác thay vì dựa vào LLM tính toán.
- **Cách kiểm thử:** Các câu sai hệ số (ref/2, ref×2, ref/3, ref×4) được sửa.
- **Tiêu chí hoàn thành:** Giảm CALCULATION_ERROR từ 30 xuống dưới 15.
- **Ưu tiên:** P2

### P2-2: Cải thiện công thức hình học (Geometry Knowledge Base)
- **File mới:** `geometry_kb.py`
- **Mục đích:** 3 lỗi FORMULA_ERROR + 5 lỗi FORMULA_ERROR làm secondary. Cung cấp công thức chuẩn: diện tích, chu vi, thể tích, tiếp tuyến, đường tròn, tam giác đồng dạng.
- **Cách kiểm thử:** Các công thức diện tích nón bị cắt, hình thoi, thập giác được áp dụng đúng.
- **Tiêu chí hoàn thành:** Có KB công thức hình học, solver sử dụng KB.
- **Ưu tiên:** P2

### P2-3: Cải thiện suy luận nhiều bước
- **File:** `solver_first.py` hoặc module mới
- **Mục đích:** 12/56 lỗi MULTI_STEP. Cần tách bài toán thành bước, lưu biến trung gian, kiểm tra từng bước.
- **Cách kiểm thử:** Các bài toán multi-step (dây đai, vùng bóng, hình vuông gấp) được giải đúng hơn.
- **Tiêu chí hoàn thành:** Giảm MULTI_STEP_REASONING_ERROR từ 12 xuống dưới 6.
- **Ưu tiên:** P2

---

## P3 — Cân nhắc sau (tác động thấp hoặc phức tạp)

### P3-1: Vision module / Diagram processing
- **File mới:** `vision.py` hoặc mở rộng `geometry.py`
- **Mục đích:** Model không đọc được hình (17% accuracy câu có hình). Cần Asy parser hoặc vision model để trích xuất thông tin từ hình.
- **Ghi chú:** Phức tạp, có thể cần model multimodal. Không ưu tiên ngay.
- **Ưu tiên:** P3

### P3-2: RAG improvement
- **File:** `retrieval.py`, `rag_pipeline.py`
- **Mục đích:** RAG làm giảm accuracy (24% vs 34%). Hit@1 = 2%, hit@5 = 3%. Cần cải thiện retrieval nếu muốn dùng RAG.
- **Ghi chú:** Hiện tại tắt RAG cho Geometry. Chỉ mở lại khi hit@k được cải thiện đáng kể.
- **Ưu tiên:** P3

### P3-3: LangGraph auto-correct
- **File:** Mở rộng pipeline
- **Mục đích:** Khi verifier phát hiện lỗi, yêu cầu LLM giải lại. Hiện không có cơ chế này.
- **Ưu tiên:** P3

---

## Fine-tuning — Khuyến nghị dataset

**KHÔNG fine-tune trên 100 câu benchmark này.** (Nguyên tắc bắt buộc)

Dataset cần bổ sung sau audit:
| Loại dataset | Mục đích | Nguồn đề xuất |
|---|---|---|
| Geometry SFT (văn bản) | Huấn luyện solver giải hình học từ văn bản | Các bài toán hình học Level 1–3 có giải étape |
| Geometry SFT (có hình) | Huấn luyện model đọc hình | Cần dataset có ảnh/SVG + Asy code tương ứng |
| RAG corpus | Cung cấp tài liệu liên quan cho retrieval | Các bài toán hình học tương tự, công thức chuẩn |
| Chỉ dùng RAG | Không dùng cho SFT | Các bài toán tham khảo, không cần fine-tune |

**Không đề xuất fine-tune trên 100 câu benchmark.** Benchmark chỉ dùng để đánh giá, không dùng để train.

---

## Tiêu chí đo lường thành công

| Chỉ số | Hiện tại (No-RAG) | Mục tiêu sau P0–P2 |
|---|---|---|
| Accuracy tổng | 34% | ≥ 50% |
| Accuracy câu có hình | 17% | ≥ 30% |
| Accuracy câu không hình | 41% | ≥ 60% |
| Evaluator false negative | 1 câu | 0 câu |
| UNPARSEABLE | 10 câu | < 3 câu |
