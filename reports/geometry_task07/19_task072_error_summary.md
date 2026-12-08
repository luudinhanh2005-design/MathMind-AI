# 19 — Error Summary (TASK 07.2)

## 1. Nguồn
- Run: `task06_trace_norag_nocache_20261208` (100 câu).
- Error dataset: `data/evaluation/error_analysis/error_dataset.csv` (64 dòng, validated).
- Taxonomy CSV: `reports/geometry_task07/18_task072_error_taxonomy.csv`.

## 2. Phân bố theo nhóm lỗi chính

| Group | Tên | Count | %/64 | FAIL | UNPARSEABLE | Diagram | Ví dụ ID |
|---|---|---:|---:|---:|---:|---:|---|
| E | Geometry | 42 | 65.6% | 39 | 3 | 25 | 2960, 2965, 2998, 3021, 3037 |
| C | Mathematical Reasoning | 7 | 10.9% | 6 | 1 | 1 | 2996, 3153, 3248, 3258, 3268 |
| B | Mathematical Knowledge | 6 | 9.4% | 5 | 1 | 1 | 3046, 3083, 3148, 3188, 3190 |
| D | Calculation | 5 | 7.8% | 5 | 0 | 0 | 3019, 3081, 3082, 3249, 3275 |
| A | Question Understanding | 2 | 3.1% | 2 | 0 | 0 | 3111, 3416 |
| H | System/Infrastructure | 2 | 3.1% | 2 | 0 | 0 | 3005, 3434 |
| A–D,F,G (không xuất hiện) | — | 0 | 0% | 0 | 0 | 0 | — |

## 3. Nhãn primary chi tiết

| Primary error | Group | Count | %/64 |
|---|---|---:|---:|
| incorrect_geometric_relation | E | 24 | 37.5% |
| diagram_perception_error | E | 12 | 18.8% |
| arithmetic_error | D | 4 | 6.3% |
| wrong_formula | B | 4 | 6.3% |
| invalid_inference | C | 3 | 4.7% |
| wrong_strategy | C | 3 | 4.7% |
| evaluator_issue | H | 2 | 3.1% |
| wrong_theorem_application | E | 2 | 3.1% |
| coordinate_geometry_error | E | 2 | 3.1% |
| wrong_theorem | B | 2 | 3.1% |
| incorrect_angle_relation | E | 2 | 3.1% |
| algebraic_manipulation_error | D | 1 | 1.6% |
| incorrect_condition_interpretation | A | 1 | 1.6% |
| incorrect_reasoning_chain | C | 1 | 1.6% |
| incorrect_target_extraction | A | 1 | 1.6% |

## 4. Phân bố theo level

| Level | FAIL | UNPARSEABLE | Total | % of 64 |
|---|---:|---:|---:|---:|
| Level 1 | 9 | 0 | 9 | 14.1% |
| Level 2 | 10 | 0 | 10 | 15.6% |
| Level 3 | 8 | 4 | 12 | 18.8% |
| Level 4 | 14 | 0 | 14 | 21.9% |
| Level 5 | 18 | 1 | 19 | 29.7% |

## 5. Tín hiệu hành động

| Tín hiệu | Count | Ý nghĩa |
|---|---:|---|
| `solver_can_help=YES` | 25 | Có thể cứu bởi solver/symbolic/subtype có công thức rõ |
| `solver_can_help=PARTIAL` | 36 | Cần solver + hiểu hình/điều kiện tốt hơn |
| `sympy_can_verify=YES` | 61 | Đa số có thể kiểm chứng bằng đại số/số |
| `rag_can_help=PARTIAL` | 10 | RAG chỉ hỗ trợ công thức/định lý; không phải nguyên nhân chính |
| `fine_tuning_candidate=YES` | 57 | Pattern lặp (diagram/geometry/reasoning) nhưng cần data chất lượng |
| `diagram_dependent=YES` | 29 | 45.3% lỗi phụ thuộc hình; giới hạn của text-only |

## 6. Điểm đáng chú ý
- **Không có lỗi F (Calculus/Advanced) và G (Final Answer format truncation)** trong tập lỗi này; tập benchmark là hình học.
- **Evaluator chỉ gây 2/64** lỗi (false negative `%`). Phần còn lại là model.
- **Geometry chiếm 65.6%** và tập trung ở `incorrect_geometric_relation` + `diagram_perception_error`.
- **UNPARSEABLE chỉ 5 câu** và đều là lỗi model (biểu thức không parse được / từ chối / biểu diễn sai), không phải parser hệ thống.