# 20 — Geometry Solver UNSUPPORTED Analysis (TASK 07.2)

## 1. Nguồn và xác minh
- Trace: `data/evaluation/runs/task06_trace_norag_nocache_20261208/predictions.csv` (`geometry_trace` JSON).
- Đếm trực tiếp từ trace (không dùng số summary cũ).
- Artifacts hỗ trợ: `08_unsupported_taxonomy.csv`, `09_unsupported_taxonomy.md`, `geometry_unsupported_analysis.csv`, `geometry_unsupported_summary.md`, `geometry_solver_candidates.md`.

## 2. Số liệu thực tế

| Metric | Count |
|---|---:|
| Total questions | 100 |
| Geometry detected | 73 |
| Solver invoked/executed | 73 |
| Eligible | 56 |
| SOLVED | 2 |
| UNSUPPORTED | 69 |
| INSUFFICIENT_DATA | 1 |
| CONTRADICTORY | 1 |
| FAILED | 0 |
| NOT_RUN | 27 |

`eligible 56 = 52 UNSUPPORTED + 2 solved + 1 insufficient + 1 contradictory`.

Solved/promoted: `3162` (L4, `coordinate_shoelace_area`), `3234` (L2, `coordinate_shoelace_area`) — cả hai PASS. Promoted & FAIL = 0.

## 3. Taxonomy UNSUPPORTED (69)

| Primary category | Count | PASS | FAIL | UNPARSEABLE | Diagram | Ghi chú |
|---|---:|---:|---:|---:|---:|---|
| Triangle | 25 | 7 | 17 | 1 | 5 | Cơ hội text-only cao nhất |
| Solid | 16 | 9 | 6 | 1 | 2 | Nhiều câu đã PASS → gain thấp |
| Circle | 14 | 3 | 11 | 0 | 9 | Phụ thuộc diagram cao |
| Quadrilateral | 8 | 1 | 7 | 0 | 6 | Shaded/folding/diagram |
| Polygon | 3 | 0 | 3 | 0 | 0 | Ít câu nhưng toàn FAIL |
| Coordinate | 3 | 1 | 1 | 1 | 0 | Không đồng nhất |
| **Total** | **69** | **21** | **45** | **3** | **22** |  |

## 4. Failure type

| Failure type | Count | Ý nghĩa |
|---|---:|---|
| `unsupported_subtype` | 52 | Target hợp lệ nhưng solver chưa có subtype |
| `target_extraction` | 17 | Target rỗng/confidence 0.2 (`solver_eligible=False`) |

Target-extraction IDs: `2998, 3005, 3019, 3021, 3046, 3130, 3148, 3153, 3243, 3275, 3277, 3278, 3313, 3366, 3367, 3418, 3425`.

## 5. Đánh giá khả năng mở rộng

| Category | Có thể công thức/thuật toán? | SymPy verify? | Rủi ro false positive | Khuyến nghị |
|---|---|---|---|---|
| Triangle (text-only cevian/median/inradius/altitude) | YES | YES | LOW | **Candidate A** |
| Polygon (orthogonal/equiangular composite) | YES | YES | MEDIUM | **Candidate B** |
| Solid | PARTIAL | YES | MEDIUM | Defer (gain thấp, 9 đã PASS) |
| Circle | PARTIAL | YES | HIGH | Defer (9/14 diagram) |
| Quadrilateral | PARTIAL | YES | HIGH | Defer (6/8 diagram) |
| Coordinate | PARTIAL | YES | MEDIUM | Defer (chỉ 3 câu, heterogeneous) |
| Target extraction | NO (cần extractor) | NO | MEDIUM | Task riêng cho target extractor |

## 6. Hai subtype đề xuất (TASK 09 / follow-up)

1. **Candidate A — Triangle cevian metrics** (ưu tiên 1): IDs `3035, 3188, 3218, 3362` (4 FAIL, 0 PASS, no diagram). Cần median/centroid/inradius/altitude-foot area. Dễ verify bằng SymPy, regression risk thấp.
2. **Candidate B — Polygon composite metrics** (ưu tiên 2): IDs `3082, 3158, 3375` (3 FAIL, 0 PASS, no diagram). Cần orthogonal decomposition / equiangular closure / regular-octagon cut relation.

Không triển khai trong TASK 07.2.

## 7. Giới hạn
- Upper bound lý thuyết nếu cứu toàn bộ UNSUPPORTED: 48 câu (45 FAIL + 3 UNPARSEABLE), không phải 69, vì 21 câu đã PASS bằng LLM.
- Nhãn category là manual audit; dùng để ưu tiên, không phải ground truth tuyệt đối.
- Không sửa solver/verifier/target extractor.