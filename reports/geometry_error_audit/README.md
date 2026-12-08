# Geometry Error Audit — MathMind-AI V2

Tổng hợp kết quả audit toàn bộ 100 câu benchmark hình học của Qwen3-4B-math-v5.

---

## 1. Kết quả audit

### Accuracy chính thức (No-RAG — baseline)
| Chỉ số | Giá trị |
|---|---|
| **Accuracy** | **34,00%** (34/100) |
| PASS / FAIL / UNPARSEABLE | 34 / 56 / 10 |
| Model | Qwen3-4B-math-v5-merged-Q4_K_M (Q4_K, 2.49 GB) |
| Provider | local (llama-server cổng 8381) |
| Cache | Tắt (0%) |
| Truncated | 0 |
| Latency TB | 19,5s |

### Accuracy (RAG ON — để so sánh)
| Chỉ số | Giá trị |
|---|---|
| **Accuracy** | **24,00%** (24/100) |
| PASS / FAIL / UNPARSEABLE | 24 / 64 / 12 |
| Latency TB | 25,5s |
| RAG dùng được | 89% |

**Kết luận RAG:** RAG làm **GIẢM** accuracy 10 điểm và tăng latency 6s/câu. No-RAG là baseline chính thức.

---

## 2. Bao nhiêu câu sai thật?

- **56 câu FAIL** (evaluator chấm sai, prediction thực sự sai)
- **10 câu UNPARSEABLE** (không thể chấm tự động)
- Trong 10 UNPARSEABLE: 1 câu là evaluator false negative (ID 3254, `\mbox{}` vs `\text{}` — thực sự đúng), 2 câu model refusal, 3 câu output lỗi, 2 câu chứa biến, 2 câu có thể là FAIL nếu evaluator parse được.

Tổng cộng: **56 câu sai thật + 1 câu evaluator chấm sai (false negative)**.

---

## 3. Nguyên nhân lớn nhất khiến model thất bại

| Nguyên nhân | Số câu (FAIL) | Tỷ lệ |
|---|---:|---:|
| **Tính toán (CALCULATION_ERROR)** | 30 | 53,6% |
| Suy luận nhiều bước (MULTI_STEP) | 12 | 21,4% |
| Đọc hình (DIAGRAM_PERCEPTION) | 4 | 7,1% |
| Đọc đề (QUESTION_UNDERSTANDING) | 3 | 5,4% |
| Công thức (FORMULA_ERROR) | 3 | 5,4% |
| Thiếu kiến thức (MISSING_KNOWLEDGE) | 3 | 5,4% |
| Evaluator chấm sai (EVALUATOR_FALSE_NEGATIVE) | 1 | 1,8% |

**Nguyên nhân lớn nhất:** Tính toán (53,6% của các câu FAIL) — model sai hệ số, sai phép số, làm tròn sai.

**Nguyên nhân cấu trúc:** Model không có Geometry Solver (chỉ giải đại số), không đọc được hình (17% accuracy câu có hình vs 41% không hình), verifier chỉ hỗ trợ 3 dạng hình học.

---

## 4. RAG có nên tiếp tục dùng trong Geometry?

**Không.** RAG ON accuracy 24% < No-RAG 34%. Hit@1 = 2%, hit@5 = 3%. Retrieval quá kém để hữu ích. No-RAG là baseline, tắt RAG cho Geometry.

---

## 5. Geometry Solver hiện tại có khả năng gì?

`try_solve()` trong `solver_first.py` **chỉ giải được đại số** (phương trình, bất phương trình, Viète). **0/100 câu hình học** được giải. Không được gọi trong pipeline đánh giá. Cần xây dựng Geometry Solver mới.

---

## 6. Cần xây dựng module nào trước?

Theo P0–P3 roadmap:
1. **P0:** Sửa evaluator (`\mbox{}`, tuple, phân số lồng căn, ký tự `$`)
2. **P1:** Geometry Parser (Asy → structured data), Geometry Solver (hình học), mở rộng Geometry Verifier
3. **P2:** Tính toán bằng SymPy, Geometry Knowledge Base, suy luận nhiều bước
4. **P3:** Vision/diagram processing, RAG improvement, LangGraph auto-correct

---

## 7. Dataset nào cần bổ sung?

**Không fine-tune trên 100 câu benchmark.**

Dataset đề xuất:
- Geometry SFT (văn bản): bài toán hình học Level 1–3 có giải étape
- Geometry SFT (có hình): cần ảnh/SVG + Asy code
- RAG corpus: các bài toán hình học tương tự, công thức chuẩn

---

## 8. Các file báo cáo đã tạo

| File | Mô tả |
|---|---|
| `error_audit.csv` | 100 dòng, chi tiết từng câu (ID, ref, pred, verdict, lỗi, nguyên nhân) |
| `error_summary.json` | Thống kê tổng hợp: accuracy, error categories, RAG comparison |
| `diagram_audit.md` | Phân tích 29 câu có hình |
| `unparseable_audit.md` | Phân tích 10 câu UNPARSEABLE |
| `rag_comparison.md` | So sánh RAG ON vs No-RAG theo từng ID |
| `engine_capability_audit.md` | Đánh giá Solver, Verifier, Geometry, RAG, LangGraph, Diagram |
| `data_consistency.md` | Kiểm tra tính toàn vẹn dữ liệu |
| `improvement_roadmap.md` | Kế hoạch P0–P3, dataset đề xuất |

---

## 9. Đề xuất TASK tiếp theo

1. **Sửa evaluator P0** (4 bug nhỏ), chạy unit test đến xanh.
2. **Xây dựng Geometry Parser** (Asy → structured data).
3. **Xây dựng Geometry Solver** (hình học cơ bản: diện tích, chu vi, thể tích).
4. **Mở rộng Geometry Verifier** (hỗ trợ ≥ 10 dạng).
5. **Đánh giá lại** trên 100 câu benchmark sau khi có Solver + Verifier.
6. **Chỉ sau đó** xem xét fine-tuning dataset (không fine-tune trên benchmark).

---

## 10. Lưu ý

- Không sửa benchmark gốc.
- Không sửa model GGUF.
- Không chạy fine-tuning.
- Không thay đổi runtime hiện tại.
- Mọi số liệu đọc trực tiếp từ file predictions.csv / report.json của hai run thật.
- Không tự tạo hoặc làm đẹp kết quả.
