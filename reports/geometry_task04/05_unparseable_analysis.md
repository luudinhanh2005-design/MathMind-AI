# 05 — UNPARSEABLE Analysis (TASK 03 run)

Tổng: **13** câu UNPARSEABLE (baseline: 10).

## Bảng chi tiết
| id | level | diag | ref | task_pred (rút gọn) | base_verdict | Phân loại nguyên nhân | Hành động đề xuất |
|---:|---|:---:|---|---|---|---|---|
| 3140 | Level 5 | False | (\tfrac{27}{8}, \tfrac{15}{8}) | \left$\frac{3}{2}, 2 \right$ | UNPARSEABLE | Model trả đáp án sai format LaTeX (`\left$...\right$` delimiter mismatch) => evaluator không parse | Hậu xử lý LaTeX/answer normalization; prompt yêu cầu format chuẩn |
| 3211 | Level 1 | True | 25\pi | \pi r^2 | FAIL | UNPARSEABLE (cần inspect evaluator) | Inspect evaluator + thêm test |
| 3268 | Level 3 | True | \dfrac{4}{25} | 1 - \frac{$$\triangle AFD$$}{$$\triangle ABC$$} | UNPARSEABLE | Model trả công thức/chưa thay số (chưa ra đáp án cụ thể) | Prompt ép final value; cải thiện reasoning/solver cho bài thiếu số liệu hoặc multi-step |
| 3218 | Level 4 | False | \sqrt{15} | \frac{6 \sqrt{105}}{7} | FAIL | Nghi ngờ evaluator không parse được biểu thức sqrt/phân số (cả 2 bên có vẻ parseable) HOẶC model trả dạng không chuẩn; cần inspect code evaluator | Kiểm tra answer_equivalence/evaluator với các biểu thức này; thêm unit test; không sửa mù |
| 3058 | Level 1 | True | 10 | \frac{10}{\sqrt{26}} | UNPARSEABLE | Nghi ngờ evaluator không parse được biểu thức sqrt/phân số (cả 2 bên có vẻ parseable) HOẶC model trả dạng không chuẩn; cần inspect code evaluator | Kiểm tra answer_equivalence/evaluator với các biểu thức này; thêm unit test; không sửa mù |
| 3190 | Level 5 | False | 256 \pi | \pi L(r_1 + r_2) + \pi r_1^2 + \pi r_2^2 | UNPARSEABLE | Model trả công thức/chưa thay số (chưa ra đáp án cụ thể) | Prompt ép final value; cải thiện reasoning/solver cho bài thiếu số liệu hoặc multi-step |
| 3037 | Level 1 | True | 180^{\circ} | Không thể xác định chính xác góc quay | UNPARSEABLE | Model không giải được / từ chối trả lời (answer-generation failure) | Prompt: yêu cầu trả final numeric/symbolic; cải thiện reasoning |
| 3114 | Level 3 | True | \frac 43 | \frac{2\sqrt{2}}{3} | UNPARSEABLE | Nghi ngờ evaluator không parse được biểu thức sqrt/phân số (cả 2 bên có vẻ parseable) HOẶC model trả dạng không chuẩn; cần inspect code evaluator | Kiểm tra answer_equivalence/evaluator với các biểu thức này; thêm unit test; không sửa mù |
| 3142 | Level 4 | False | 4 | \frac{4\sqrt{7/11}}{1} | PASS | Nghi ngờ evaluator không parse được biểu thức sqrt/phân số (cả 2 bên có vẻ parseable) HOẶC model trả dạng không chuẩn; cần inspect code evaluator | Kiểm tra answer_equivalence/evaluator với các biểu thức này; thêm unit test; không sửa mù |
| 3330 | Level 5 | False | 54^\circ | \text{Không đủ thông tin để xác định góc } \angle FDE. | FAIL | Model không giải được / từ chối trả lời (answer-generation failure) | Prompt: yêu cầu trả final numeric/symbolic; cải thiện reasoning |
| 3082 | Level 5 | False | 2000 \sqrt{2} - 2000 | \sqrt{s^2-x^2} | UNPARSEABLE | Model trả công thức/chưa thay số (chưa ra đáp án cụ thể) | Prompt ép final value; cải thiện reasoning/solver cho bài thiếu số liệu hoặc multi-step |
| 3188 | Level 4 | False | 4 | \frac{3\sqrt{7}}{2} | FAIL | Nghi ngờ evaluator không parse được biểu thức sqrt/phân số (cả 2 bên có vẻ parseable) HOẶC model trả dạng không chuẩn; cần inspect code evaluator | Kiểm tra answer_equivalence/evaluator với các biểu thức này; thêm unit test; không sửa mù |
| 3254 | Level 1 | False | 144 \mbox{ m}^3 | 144\text{ m}^3 | UNPARSEABLE | Evaluator/định dạng dataset: ref có `\mbox{ m}^3`, evaluator không parse được unit dạng này (left parse được 144 m3, right unparseable) | Sửa evaluator normalize unit (\mbox/\text m^3) hoặc normalize dataset; thêm test |

## Phân nhóm nguyên nhân
| Nhóm | Số câu | IDs |
|---|---:|---|
| Model trả công thức/chưa thay số (không có final concrete answer) | 4 | 3211, 3268, 3190, 3082 |
| Model từ chối/không đủ thông tin | 2 | 3037, 3330 |
| Nghi ngờ evaluator parse fail trên biểu thức sqrt/phân số hợp lệ | 5 | 3058, 3114, 3218, 3188, 3142 |
| Format LaTeX sai từ model | 1 | 3140 |
| Evaluator/dataset unit normalization (`\mbox`) | 1 | 3254 |

## Kết luận
- Ít nhất **2 câu** (3254, có thể 3140 một phần) có dấu hiệu evaluator/format issue, không phải lỗi toán hoàn toàn.
- **5 câu** nghi ngờ evaluator parse limitation (cần kiểm tra bằng unit test với chính các biểu thức này) — đây là rủi ro false-UNPARSEABLE.
- **6 câu** là lỗi model (từ chối, công thức, format hỏng).
- Không được sửa evaluator chỉ để tăng accuracy; nhưng cần sửa bug parse thật nếu xác nhận bằng test.
