# 07 — Solver A/B Test (Subset 20)

## Trạng thái: PARTIAL (subset 20/100)

## Thiết kế
- Subset cố định 20 câu: 4/level (file `reports/geometry_task06/ab_subset_20.csv`).
- ON: lấy từ run full `task06_trace_norag_nocache_20261208` (GEOMETRY_SOLVER_ENABLED=1 mặc định).
- OFF: run `task06_solver_off_subset20_20261208` với `GEOMETRY_SOLVER_ENABLED=0` (toggle env; default ON không đổi).
- Cùng model v5, no-RAG, no-cache, local, workers=1, cùng dataset subset.

## Kết quả subset 20
| Metric | Solver ON | Solver OFF | Difference |
|---|---:|---:|---:|
| PASS | 8 | 12 | -4 |
| FAIL | 10 | 6 | 4 |
| UNPARSEABLE | 2 | 2 | 0 |
| Same verdict | 16 |  |  |
| ON better | 0 |  |  |
| OFF better | 4 |  |  |

## Phân tích khác biệt
4 câu OFF đúng / ON sai: 3053, 3148, 3259, 3397.
Kiểm tra trace ON cho 4 câu này:
- 3053: promoted=False, solver_status=NOT_RUN, final_source=LOCAL_LLM -> **khác biệt do LLM nondeterminism**, không phải solver.
- 3148: promoted=False, solver_status=UNSUPPORTED, fallback=target_not_ok -> **nondeterminism**.
- 3259: promoted=False, solver_status=NOT_RUN -> **nondeterminism**.
- 3397: promoted=False, solver_status=UNSUPPORTED, fallback=solver_unsupported -> **nondeterminism**.

Không có câu nào solver ON promoted làm sai. Không có on_better.

## Kết luận A/B subset
- Không có bằng chứng solver gây regression (không có promoted fail/regression).
- Không có bằng chứng solver cải thiện accuracy trên subset này (0 on_better; 4 off_better đều là nondeterminism).
- A/B bị nhiễu bởi nondeterminism LLM. Cần lặp lại với deterministic config hoặc nhiều lần chạy.

## Hạn chế
- Chỉ 20 câu.
- Không phải 2 run độc lập cùng lúc; ON lấy từ full run, OFF chạy riêng.
- Chưa có full 100 A/B.
