# 04 — Evaluator Audit

## Phạm vi
Audit `answer_equivalence.py` (compare_answers/_prepare/_split_unit) dựa trên 13 UNPARSEABLE của TASK 03.

## Kết quả kiểm tra 13 UNPARSEABLE

| id | Ref | Pred | Kết luận | Bằng chứng |
|---:|---|---|---|---|
| 3254 | `144 \mbox{ m}^3` | `144\text{ m}^3` | **Evaluator bug (real, proven)**: `_split_unit` không nhận `\mbox{}` => ref không parse unit, dẫn tới UNPARSEABLE dù giá trị+đơn vị tương đương. | `compare_answers` trước fix: UNPARSEABLE. Sau fix: PASS. Test: `tests/test_answer_equivalence_task05.py`. |
| 3218 | `\sqrt{15}` | `\frac{6 \sqrt{105}}{7}` | Parse failure (LaTeX \frac/\sqrt không được sympy parse trực tiếp) nhưng **đáp án sai** (8.783 vs 3.873). Không phải false negative. | sympy parse error; numeric khác nhau. |
| 3058 | `10` | `\frac{10}{\sqrt{26}}` | Parse failure, **đáp án sai** (1.961 vs 10). | sympy parse error trên pred. |
| 3114 | `\frac 43` | `\frac{2\sqrt{2}}{3}` | Parse failure cả 2, **đáp án sai** (0.943 vs 1.333). | sympy parse error. |
| 3142 | `4` | `\frac{4\sqrt{7/11}}{1}` | Parse failure pred, **đáp án sai** (3.191 vs 4). | sympy parse error. |
| 3188 | `4` | `\frac{3\sqrt{7}}{2}` | Parse failure pred, **đáp án sai** (3.969 vs 4). | sympy parse error. |
| 3140 | tuple ref | `\left$\frac{3}{2}, 2 \right$` | Model format lỗi (`\left$`), evaluator không parse. **Model invalid format**. | raw pred có delimiter mismatch. |
| 3211 | `25\pi` | `\pi r^2` | Model trả công thức (chứa biến r), không phải final value. **Model no final answer**. | sympy/compare không thể xem là giá trị bằng 25pi. |
| 3268 | `4/25` | biểu thức tam giác | Model trả biểu thức hình học, không final numeric. | Model failure. |
| 3190 | `256 \pi` | công thức L,r1,r2 | Model trả công thức, không thay số. | Model failure. |
| 3037 | `180^\circ` | "Không thể xác định..." | Model từ chối/refusal. | Model failure. |
| 3330 | `54^\circ` | "Không đủ thông tin..." | Model từ chối/refusal. | Model failure. |
| 3082 | `2000\sqrt{2}-2000` | `\sqrt{s^2-x^2}` | Model trả công thức biến. | Model failure. |

## Bug đã chứng minh
- **\mbox unit normalization** (`answer_equivalence.py` `_LATEX_UNIT_RE`): thiếu `mbox` so với `text/textrm/mathrm/operatorname`. 
- Fix nhỏ đã áp dụng: thêm `mbox` vào regex. Có test.
- Ảnh hưởng: 3254 chuyển UNPARSEABLE -> PASS (đúng toán học). Không làm PASS câu sai.

## Không sửa (chưa đủ bằng chứng an toàn)
- Parse LaTeX `\frac/\sqrt` tổng quát: 5 case sẽ chuyển UNPARSEABLE -> FAIL (đúng hơn), nhưng cần test rộng để tránh side effect; không làm trong TASK 05 ngoài ghi nhận.
- Không nới lỏng so sánh công thức biến.

## Kết luận
- False negative evaluator được chứng minh: **1 câu (3254)**.
- Các case sqrt UNPARSEABLE còn lại: chủ yếu là **parse limitation + đáp án sai** (sẽ thành FAIL nếu parse được), không phải false negative PASS.
