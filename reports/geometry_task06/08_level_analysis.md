# 08 — Level Analysis

## Accuracy by level (TASK 06 full run)
| Level | n | PASS | FAIL | UNPARSEABLE | Accuracy | Solver invoked | Solved | Verified | Promoted |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| L1 | 20 | 11 | 6 | 3 | 55% | 14 | 0 | 0 | 0 |
| L2 | 20 | 10 | 10 | 0 | 50% | 10 | 1 | 1 | 1 |
| L3 | 20 | 8 | 10 | 2 | 40% | 13 | 0 | 0 | 0 |
| L4 | 20 | 6 | 14 | 0 | 30% | 17 | 1 | 1 | 1 |
| L5 | 20 | 1 | 19 | 0 | 5% | 19 | 0 | 0 | 0 |

(FAIL/UNPARSEABLE theo level lấy từ prediction verdict counts; PASS/solver từ trace summary.)

## Quan sát
- Solver được gọi nhiều (73/100) nhưng chỉ SOLVED 2, VERIFIED 2, PROMOTED 2.
- Cả 2 promoted đều PASS (L2 id 3234, L4 id 3162) — cả hai là `coordinate_shoelace_area`.
- L5: solver invoked 19/20 nhưng solved 0. Solver gần như không giúp L5.
- L4: invoked 17/20, solved 1. Coverage rất thấp.
- 69/73 invoked cases kết quả UNSUPPORTED. 27/100 không được nhận diện geometry (classifier cho general) nhưng model vẫn có thể làm đúng/ sai.

## Câu hỏi đánh giá
- Solver xử lý tốt nhóm nào? **Chỉ thấy coordinate_shoelace_area (2 case)**.
- Nhóm thường abstain? **Hầu hết**; đặc biệt L4-L5.
- VERIFIED nhưng FAIL? **Không có**.
- Solver có xác định sai target? **Không có bằng chứng promoted sai**; có 1 case contradictory+FAILED (id 3336) nhưng không promoted.
- Solver chỉ hỗ trợ bài đơn giản? **Đúng trên bằng chứng hiện tại**.
