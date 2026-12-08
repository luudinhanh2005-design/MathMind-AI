# 06 — LaTeX Parser Audit

## Phạm vi
`answer_equivalence.py` (`_prepare`, `_split_unit`, `_LATEX_UNIT_RE`, compare_answers).

## Các case đã kiểm tra
| Case | Kết quả | Ghi chú |
|---|---|---|
| `\mbox{m^3}` / `\text{m^3}` | PASS sau fix | Bug thật đã sửa (TASK 05/06). |
| `\frac{a}{b}` đơn giản | PASS (đã có) |  |
| `\dfrac` | PASS (normalize) |  |
| `\sqrt{}` parse qua sympy | Một số case UNPARSEABLE (\frac+\sqrt tổ hợp) | 5 case task03/task06 vẫn UNPARSEABLE nhưng đáp án sai (không phải false PASS). |
| Tuple `(a,b)` | Parse được dạng đơn giản; tuple có `\tfrac` có thể UNPARSEABLE | Case 3140. |
| Đơn vị `\text{}`, `\mathrm{}` | Được nhận diện |  |
| Đơn vị `\mbox{}` | Được nhận diện sau fix |  |
| Degree `^\circ` | Được nhận diện |  |
| Decimal/fraction equivalence | Có cơ chế numeric | Cần giữ ngưỡng an toàn. |

## Bug đã sửa (có bằng chứng)
- Thêm `mbox` vào `_LATEX_UNIT_RE`.
- Test: `tests/test_answer_equivalence_task05.py`.
- Offline rescoring: chỉ id 3254 đổi UNPARSEABLE->PASS trên cả baseline và task03.

## Không sửa trong TASK 06
- Parser tổng quát cho `\frac/\sqrt/\tfrac` trong sympy path: cần refactor lớn hơn + regression tests rộng. 5 case hiện tại nếu parse được sẽ thành FAIL (đúng hơn), không tăng accuracy.
- Không nới lỏng equivalence.

## Rủi ro còn lại
- Tuple chứa `\tfrac` (3140) -> UNPARSEABLE.
- Biểu thức sqrt lồng/frac phức tạp -> UNPARSEABLE.
