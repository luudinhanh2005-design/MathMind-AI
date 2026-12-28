# Đo hiệu quả từng module (tất định)

- Bộ đề: `data/evaluation/benchmark/canonical_v1.csv`
- SHA256: `e063b630937194f0dc8caf8c5bb45e3632fe3f18e66760f79157908a6256c381`
- Số ca: 342
- Commit: `ccbce4b0a8028a42d2ab45be4d53bd759a89b20b`
- Thời điểm: 2026-12-20T14:32:20+0700

| Module | Xử lý | Bỏ qua | Đúng / tổng | Đúng / đã xử lý | p50 | p95 |
|---|---|---|---|---|---|---|
| solver_first | 2/342 (0.6%) | 340 | 2/342 (0.6%) | 100.0% | 0.14 ms | 0.84 ms |
| math_tools | 1/342 (0.3%) | 341 | 1/342 (0.3%) | 100.0% | 0.34 ms | 1.11 ms |
| steps | 3/342 (0.9%) | 339 | 3/342 (0.9%) | 100.0% | 0.69 ms | 19.65 ms |
| geometry | 6/100 (6.0%) | 94 | 6/100 (6.0%) | 100.0% | 1.39 ms | 11.43 ms |

## Theo nguồn đề

### solver_first

| Nguồn | Tổng | Xử lý | Đúng |
|---|---|---|---|
| baseline_hard | 142 | 0 | 0 |
| rag_eval_100 | 100 | 2 | 2 |
| rag_eval_geometry | 100 | 0 | 0 |

### math_tools

| Nguồn | Tổng | Xử lý | Đúng |
|---|---|---|---|
| baseline_hard | 142 | 0 | 0 |
| rag_eval_100 | 100 | 1 | 1 |
| rag_eval_geometry | 100 | 0 | 0 |

### steps

| Nguồn | Tổng | Xử lý | Đúng |
|---|---|---|---|
| baseline_hard | 142 | 0 | 0 |
| rag_eval_100 | 100 | 3 | 3 |
| rag_eval_geometry | 100 | 0 | 0 |

### geometry

| Nguồn | Tổng | Xử lý | Đúng |
|---|---|---|---|
| rag_eval_geometry | 100 | 6 | 6 |

