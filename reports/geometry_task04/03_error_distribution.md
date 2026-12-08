# 03 — Error Distribution (TASK 03 run)

## Tổng quan
- PASS: 36
- FAIL: 51
- UNPARSEABLE: 13

## Phân bố nhóm lỗi (heuristic, 64 câu không PASS)
| Nhóm lỗi (heuristic) | Số câu | % trong 64 câu không PASS |
|---|---:|---:|
| Mathematical_Reasoning | 29 | 45.3% |
| Diagram_Understanding/Mathematical_Reasoning | 17 | 26.6% |
| Evaluator/Answer_Generation | 11 | 17.2% |
| Question_Understanding | 3 | 4.7% |
| Answer_Generation | 2 | 3.1% |
| Question_Understanding/Answer_Generation | 2 | 3.1% |

> Lưu ý: phân loại dựa trên heuristic từ prediction/reference/has_diagram; **không có solver-trace per question** trong run. Các nhãn `INSUFFICIENT_EVIDENCE` ở CSV cho biết phần không chứng minh được.

## Phân bố theo Level (câu không PASS)
| Level | FAIL | UNPARSEABLE | Tổng không PASS |
|---|---:|---:|---:|
| Level 1 | 6 | 4 | 10 |
| Level 2 | 9 | 0 | 9 |
| Level 3 | 9 | 2 | 11 |
| Level 4 | 12 | 3 | 15 |
| Level 5 | 15 | 4 | 19 |

## Phân bố theo has_diagram
| has_diagram | PASS | FAIL | UNPARSEABLE | Accuracy |
|---|---:|---:|---:|---:|
| False | 31 | 32 | 8 | 43.7% |
| True | 5 | 19 | 5 | 17.2% |

## Top 3 nhóm lỗi (theo yêu cầu)
1. **Mathematical_Reasoning** (29 câu, 45.3% lỗi): model ra sai giá trị — sai công thức/tính toán/bỏ bước. Cần trace chi tiết từng câu để tách calculation vs reasoning.
2. **Diagram_Understanding/Mathematical_Reasoning** (17 câu, 26.6% lỗi): câu có hình hoặc phụ thuộc hình; model không có thị giác/không đọc được quan hệ hình. (Nhãn gộp vì không có trace chứng minh nguyên nhân đơn lẻ.)
3. **Evaluator/Answer_Generation (UNPARSEABLE liên quan parse/format)** (11 câu, 17.2% lỗi): gồm UNPARSEABLE do model trả công thức/từ chối/format hỏng và một phần nghi ngờ evaluator parse fail.

## Ghi chú phương pháp
- Không gán "solver bug" vì không có log solver activation per-question trong run benchmark.
- `geometry_parser_status/target_extraction_status/solver_status` trong CSV được đánh dấu `INSUFFICIENT_EVIDENCE` khi không có trace.
