# Data Consistency Report

Nguồn: Kiểm tra đối chiếu giữa dataset, No-RAG predictions, RAG predictions, và report.json.

---

## 1. Dataset (`data/evaluation/rag_eval_geometry.csv`)

| Kiểm tra | Kết quả |
|---|---|
| Tổng số câu | 100 |
| Level 1–5, mỗi level 20 câu | ✅ Đúng (20/level) |
| Câu có hình | 29 (29%) |
| Câu không hình | 71 (71%) |
| Câu trùng lặp (ID) | 0 |
| Câu trùng lặp (nội dung) | 0 |
| Cột `question` trống | 0 |
| Cột `reference_answer` trống | 0 |
| Cột `labels` trống | 100 (rỗng toàn bộ) |
| Subject | geometry (100/100) |
| Đã được đưa vào train data | Không (xác nhận qua `sft/train.jsonl` và `math_all_train.csv`) |

---

## 2. No-RAG Predictions (`v5_clean_norag_20261207/predictions.csv`)

| Kiểm tra | Kết quả |
|---|---|
| Tổng số dòng | 100 |
| IDs khớp dataset | ✅ 100/100 |
| ID bị thiếu | 0 |
| ID bị trùng | 0 |
| Reference khớp dataset gốc | ✅ 100/100 |
| Model | `Qwen3-4B-math-v5-merged-Q4_K_M` ✅ |
| Provider | `local` ✅ |
| Cache hit | 0% ✅ |
| Truncated | 0 ✅ |
| Runtime error | 0 ✅ |
| Accuracy (tính từ CSV) | 34.0% |
| Accuracy (từ report.json) | 34.0% ✅ (khớp) |

---

## 3. RAG Predictions (`v5_clean_rag_20261207/predictions.csv`)

| Kiểm tra | Kết quả |
|---|---|
| Tổng số dòng | 100 |
| IDs khớp dataset | ✅ 100/100 |
| ID bị thiếu | 0 |
| ID bị trùng | 0 |
| Reference khớp dataset gốc | ✅ 100/100 |
| Model | `Qwen3-4B-math-v5-merged-Q4_K_M` ✅ |
| Provider | `local` ✅ |
| Cache hit | 0% ✅ |
| Truncated | 0 ✅ |
| Runtime error | 0 ✅ |
| Accuracy (tính từ CSV) | 24.0% |
| Accuracy (từ report.json) | 24.0% ✅ (khớp) |
| RAG dùng được | 89% |

---

## 4. Đối chiếu hai run

| Mục | No-RAG | RAG ON | Khác biệt |
|---|---|---|---|
| Dataset | Cùng | Cùng | Giống |
| Prompt | Cùng | Cùng | Giống |
| Evaluator | Cùng | Cùng | Giống |
| Model GGUF | Cùng | Cùng | Giống (v5, Q4_K) |
| Cấu hình sinh | Giống | Giống | Giống |
| Timeout | Giống | Giống | Giống |
| Sampling parameters | Giống | Giống | Giống |
| Cache | Tắt | Tắt | Giống |
| RAG | Tắt | Bật | RAG ON dùng retrieved context |

Hai run hoàn toàn tương đồng ngoại trừ bật/tắt RAG. So sánh accuracy là hợp lệ.

---

## 5. Cảnh báo dữ liệu (warnings)

| # | Cảnh báo | Chi tiết | Mức độ ảnh hưởng |
|---|---|---|---|
| 1 | `labels` cột rỗng toàn bộ | 100/100 câu có `labels = NaN` | Không thể phân loại theo label, phải suy từ nội dung |
| 2 | UNPARSEABLE overlap nhóm FAIL | Không có (UNPARSEABLE và FAIL được phân biệt rõ ràng) | — |
| 3 | Evaluator false negative | 1 câu (ID 3254: `\mbox{}` vs `\text{}`) | Accuracy thực tế có thể là 35% nếu sửa evaluator |
| 4 | ID 3114 và 3268 xuất hiện cả trong FAIL và UNPARSEABLE | 3114: UNPARSEABLE trong evaluator nhưng nếu parse được sẽ là FAIL (4√3/3 ≠ 4/3). 3268: UNPARSEABLE (chứa biến) nhưng cũng nằm trong nhóm Đọc đề | Cần phân biệt evaluator verdict vs nguyên nhân thực tế |
| 5 | Danh sách "Sai công thức" ban đầu có 16 ID nhưng báo cáo ghi 15 | Đã được kiểm tra lại: danh sách chính xác là 3 ID (3218, 3233, 3323) làm primary FORMULA_ERROR. Các ID khác được phân loại thành CALCULATION_ERROR, MULTI_STEP, v.v. | Không ảnh hưởng, đã được sửa đúng |

---

## 6. Không có vấn đề nào sau:

- Không có ID bị thiếu trong cả hai run.
- Không có ID bị trùng.
- Không có reference không khớp dataset.
- Không có prediction không khớp output thực tế.
- Không có model/provider không chính xác.
- Không có trạng thái evaluator không hợp lệ.
- Không có cache/truncated sai.
- Không có fine-tuning, không thay đổi GGUF.
- Không dùng benchmark để train.
