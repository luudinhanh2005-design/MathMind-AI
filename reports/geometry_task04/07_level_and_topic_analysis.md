# 07 — Level and Topic Analysis

## 1) Theo Level (TASK 03 run, v5 no-RAG no-cache)
| Level | n | PASS | FAIL | UNPARSEABLE | Accuracy |
|---|---:|---:|---:|---:|---:|
| Level 1 | 20 | 10 | 6 | 4 | 50% |
| Level 2 | 20 | 11 | 9 | 0 | 55% |
| Level 3 | 20 | 9 | 9 | 2 | 45% |
| Level 4 | 20 | 5 | 12 | 3 | 25% |
| Level 5 | 20 | 1 | 15 | 4 | 5% |

### Nhận xét
- **Level 1-2**: ~50-55%, lỗi chủ yếu tính toán/hiểu sai đơn giản hoặc UNPARSEABLE format.
- **Level 3**: giảm còn 45%, bắt đầu nhiều bài nhiều bước.
- **Level 4**: 25% (baseline 35%). Có 6 regression/improvement churn nhưng net -2. Các câu regressed L4 đều là đáp án sai khác (không phải parse fail) => biến động reasoning hoặc thiếu ổn định.
- **Level 5**: 5% (1/20). Gần như không giải được. 4/20 UNPARSEABLE (model từ chối/công thức/format). Đây là trần năng lực hiện tại của model+pipeline cho bài hình khó.

## 2) Theo có hình / không hình
| has_diagram | n | PASS | FAIL | UNPARSEABLE | Accuracy |
|---|---:|---:|---:|---:|---:|
| False | 52 | 21 | 26 | 5 | 40.4% |
| True | 48 | 15 | 25 | 8 | 31.3% |

Câu có hình yếu hơn 9.1 điểm %. Nhưng `has_diagram` không đồng nghĩa model nhìn thấy hình (benchmark text-only). Nhãn này có thể phản ánh bài vốn phụ thuộc hình/quan hệ hình học phức tạp hơn.

## 3) Theo dạng toán (heuristic từ câu hỏi)
> Heuristic keyword-based; chỉ để định hướng, không phải ground truth taxonomy.

| Dạng (heuristic) | n | PASS | FAIL | UNPARSEABLE | Accuracy |
|---|---:|---:|---:|---:|---:|
| triangle | 11 | 2 | 8 | 1 | 18.2% |
| coordinate | 11 | 5 | 6 | 0 | 45.5% |
| angle | 14 | 4 | 8 | 2 | 28.6% |
| solid | 6 | 0 | 5 | 1 | 0.0% |
| quadrilateral | 9 | 4 | 4 | 1 | 44.4% |
| circle | 3 | 2 | 0 | 1 | 66.7% |
| polygon | 4 | 2 | 2 | 0 | 50.0% |
| other/area/perimeter | 42 | 17 | 18 | 7 | 40.5% |

*(Nhóm có thể chồng lấn nhỏ do heuristic; xem CSV để biết nhãn từng câu.)*

## 4) Dạng yếu nhất (ưu tiên phân tích)
- **Level 5 nói chung**: 1/20. Bài nhiều bước, hình học tổ hợp, cần suy luận dài.
- **Solid geometry (heuristic)**: 0/6 trong mẫu nhận diện được — rất yếu.
- **Triangle/angle**: accuracy thấp (18-29%), nhiều sai số/quan hệ góc.
- **Câu có hình**: 31.3%.

## 5) Khả năng cải thiện
| Nhóm | Code/rule có thể giúp? | Cần prompt/inference? | Cần data/fine-tune? |
|---|---|---|---|
| UNPARSEABLE parse/format | Có (evaluator normalization, answer extraction) | Có (ép format) | Không |
| Solid/volume cơ bản có số liệu rõ | Có (solver) | Ít | Có thể |
| Triangle angle/length cơ bản | Có (solver) | Ít | Có thể |
| Diagram-dependent reasoning | Hạn chế | Có | Có (data + multimodal/Asy) |
| Level 5 multi-step proof-like/olympiad-style | Rất hạn chế | Có | Có (rõ rệt) |
