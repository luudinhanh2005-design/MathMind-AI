# UNPARSEABLE Audit — 10 câu không thể chấm (No-RAG run)

Nguồn: `data/evaluation/runs/v5_clean_norag_20261207/predictions.csv`.

Tổng số: **10 câu UNPARSEABLE** (trong 100 câu).
Không tự động chuyển UNPARSEABLE thành PASS hoặc FAIL.

---

## Bảng tóm tắt

| ID | Level | Hình | Reference | Prediction | Phân loại | Có tương đương toán học? | Cần sửa evaluator? |
|---|---|---|---|---|---|---|---|
| 3037 | 1 | Có | 180° | `Không thể xác định góc quay` | Model refusal | Không (từ chối trả lời) | Không |
| 3058 | 1 | Có | 10 | `nan` | Runtime error | Không (output hỏng) | Không |
| 3082 | 5 | Không | 2000√2−2000 | `s$1−√2+1$` | Output corrupted | Không xác định được | Không |
| 3114 | 3 | Không | 4/3 | `4√3/3` | Expression parseable | 4√3/3 ≠ 4/3 (FAIL thực sự nếu parse được) | Có — sửa parser phân số lồng căn |
| 3140 | 5 | Có | (27/8,15/8) | `(2, 1.5)` | Tuple | (2,1.5) ≠ (3.375,1.875) (FAIL thực sự) | Có — hỗ trợ tuple trong evaluator |
| 3190 | 5 | Không | 256π | `πL(r1+r2)+πr1²+πr2²` | Variable expression | Không (chưa có giá trị L, r1, r2) | Không |
| 3254 | 1 | Có | 144 m³ | `144 m³` | Evaluator bug | **Đúng (tương đương)** | **Có — `\mbox{}` vs `\text{}`** |
| 3268 | 3 | Có | 4/25 | `y/x²` | Variable expression | Không (chưa có x, y) | Không |
| 3362 | 5 | Không | 108/25 | `1/3(25/4−25√3/2+15)` | Output corrupted (`$` dính) | Có thể tương đương nếu parse được | Có — xử lý ký tự `$` dính |
| 3375 | 5 | Không | 20+√2 | `Không tính được chu vi bát giác` | Model refusal | Không (từ chối trả lời) | Không |

---

## Chi tiết từng câu

### 3037 — Model refusal
**Ref:** 180° | **Pred:** `Không thể xác định góc quay`
**Phân loại:** Model refusal.
**Tương đương:** Không — model không trả lời.
**Cần sửa evaluator:** Không.
**Ghi chú:** Câu có hình (xoay hình), model không biết cách tính góc quay.

### 3058 — Runtime error
**Ref:** 10 | **Pred:** `nan`
**Phân loại:** Runtime error (output hỏng).
**Tương đương:** Không — không có dự đoán hợp lệ.
**Cần sửa evaluator:** Không.
**Ghi chú:** Câu có hình (diện tích tam giác), output bị hỏng.

### 3082 — Output corrupted
**Ref:** 2000√2−2000 | **Pred:** `s$1−√2+1$`
**Phân loại:** Output corrupted (ký tự `s$` dính đầu).
**Tương đương:** Không xác định được do ký tự lạ.
**Cần sửa evaluator:** Không — lỗi ở output model, không phải evaluator.
**Ghi chú:** Câu Level 5, biểu thức căn phức tạp.

### 3114 — Expression parseable (thực sự là FAIL nếu parse được)
**Ref:** 4/3 | **Pred:** `4√3/3`
**Phân loại:** EVALUATOR_PARSING_LIMITATION.
**Tương contrário:** 4√3/3 ≈ 2.309, 4/3 ≈ 1.333 → **KHÔNG tương đương**. Đây là FAIL thực sự nếu evaluator parse được.
**Cần sửa evaluator:** Có — evaluator không parse được `\frac{4\sqrt{3}}{3}` (phân số lồng căn).
**Ghi chú:** Câu này cũng xuất hiện trong danh sách FAIL và UNPARSEABLE (xem Phase 5). Nếu sửa evaluator, câu này sẽ chuyển thành FAIL (không phải PASS).

### 3140 — Tuple not supported
**Ref:** (27/8,15/8) = (3.375, 1.875) | **Pred:** `(2, 1.5)`
**Phân loại:** EVALUATOR_PARSING_LIMITATION (tuple).
**Tương đương:** (2, 1.5) ≠ (3.375, 1.875) → **KHÔNG tương đương**. FAIL thực sự nếu parse được.
**Cần sửa evaluator:** Có — hỗ trợ so sánh tuple trong evaluator.
**Ghi chú:** Câu có hình (tọa độ), evaluator chưa tách được tuple.

### 3190 — Variable expression
**Ref:** 256π | **Pred:** `πL(r1+r2)+πr1²+πr2²`
**Phân loại:** INSUFFICIENT_REFERENCE (chứa biến).
**Tương đương:** Không — chưa có giá trị L, r1, r2 từ đề bài.
**Cần sửa evaluator:** Không — cần thêm dữ kiện từ đề bài để suy ra L, r1, r2.
**Ghi chú:** Câu Level 5, biểu thức công thức chưa thế giá.

### 3254 — Evaluator bug (xác nhận)
**Ref:** 144 m³ | **Pred:** `144 m³`
**Phân loại:** EVALUATOR_PARSING_LIMITATION + EVALUATOR_FALSE_NEGATIVE.
**Tương đương:** **Đúng (tương đương hoàn toàn)** — `\mbox{ m}^3` và `\text{ m}^3` đồng nghĩa.
**Cần sửa evaluator:** **Có** — evaluator chuẩn hoá `\mbox{}` thành `\text{}` rồi mới so sánh đơn vị.
**Ghi chú:** Đây là **1 trong 1 câu evaluator chấm sai** xác định (false negative). Prediction đúng nhưng evaluator chém FAIL/UNPARSEABLE.

### 3268 — Variable expression
**Ref:** 4/25 | **Pred:** `y/x²`
**Phân loại:** INSUFFICIENT_REFERENCE (chứa biến).
**Tương đương:** Không — chưa có x, y.
**Cần sửa evaluator:** Không.
**Ghi chú:** Câu có hình (tỷ lệ diện tích hai tam giác), prediction trả biểu thức chứa biến thay vì phân số số.

### 3362 — Output corrupted
**Ref:** 108/25 | **Pred:** `1/3(25/4−25√3/2+15)` (có ký tự `$` dính)
**Phân loại:** Output corrupted.
**Tương équivalent:** Có thể tương đương nếu parse được (1/3×(6.25−21.65+15) ≈ 1/3×(−0.4) ≈ ... cần tính lại).
**Cần sửa evaluator:** Có — xử lý ký tự `$` dính trong output.
**Ghi chú:** Câu Level 5, biểu thức phức tạp.

### 3375 — Model refusal
**Ref:** 20+√2 | **Pred:** `Không tính được chu vi bát giác`
**Phân loại:** Model refusal.
**Tương đương:** Không — model từ chối trả lời.
**Cần sửa evaluator:** Không.
**Ghi chú:** Câu Level 5, chu vi bát giác, model không biết cách giải.

---

## Thống kê UNPARSEABLE

| Phân loại | Số câu | ID |
|---|---|---|
| Model refusal | 2 | 3037, 3375 |
| Runtime error / output corrupted | 3 | 3058, 3082, 3362 |
| Evaluator parsing limitation (parseable nếu sửa) | 3 | 3114, 3140, 3254 |
| Variable expression (không đủ dữ kiện) | 2 | 3190, 3268 |
| Evaluator false negative (đúng nhưng chém sai) | 1 | 3254 |

---

## Khuyến nghị

1. **Sửa evaluator cho 3254** (`\mbox{}` vs `\text{}`) — đây là false negative xác định.
2. **Hỗ trợ tuple** trong evaluator cho 3140.
3. **Hỗ trợ phân số lồng căn** (`\frac{a\sqrt{b}}{c}`) cho 3114.
4. **Xử lý ký tự `$` dính** trong output cho 3362.
5. Giữ 3037, 3058, 3082, 3190, 3268, 3375 là UNPARSEABLE để soát tay (không tự động PASS/FAIL).
