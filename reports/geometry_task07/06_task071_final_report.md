# 06 — TASK 07.1 Final Report

## A. Trạng thái
**PARTIAL/COMPLETE (theo tiêu chí audit): COMPLETE cho các mục bắt buộc**

Đã hoàn thành: Phase 0-6, 3 repeats, comparison CSV, variance analysis, manifest audit/policy, test, report.

## B. Model và inference config thực tế
- Model v5 GGUF: `Qwen3-4B-math-v5-merged-Q4_K_M.gguf` (sha256 `cbae94b4...a9f3`, Q4_K-Medium, 2.5GB)
- llama-server: `http://127.0.0.1:8381`, build `b12606-e412c6f46`, n_ctx 12288, total_slots 4
- Server default sampling: temp=0.6000000238418579, top_k=20, top_p=0.949999988079071, min_p=0.05000000074505806, repeat_penalty=1.0, seed=4294967295
- Client effective: temperature=0.2, top_p=0.9 (local_llm default), max_tokens theo mode, seed=42 khi set env, enable_thinking=False.
- Solver OFF cho repeat (cô lập LLM).

## C. Kết quả 3 lần repeat (subset 20)
| Run | Accuracy | PASS | FAIL | UNPARSEABLE | Mean | P95 |
|---|---:|---:|---:|---:|---:|---:|
| repeat01 | 55.00% | 11 | 7 | 2 | 13.85s | 38.91s |
| repeat02 | 50.00% | 10 | 7 | 3 | 14.01s | 40.99s |
| repeat03 | 50.00% | 10 | 8 | 2 | 15.36s | 61.05s |
| Mean ± Std | 51.67% ± 2.89pp |  |  |  |  |  |

## D. Stability
- Verdict stable: 18/20 (90%)
- Exact output stable: 18/20 (90%)
- Normalized answer stable: 18/20 (90%)
- Output changed but verdict same: 0
- Answer changed and verdict changed: 2

Câu không ổn định:
- 3053 (L2): PASS/FAIL/FAIL (2π vs π/π) — nondeterminism làm rơi câu đúng.
- 3375 (L5): FAIL/UNPARSEABLE/FAIL (18+2sqrt(2) / 27sqrt(3)/2 / 18+2sqrt(2)) — output bất ổn.

## E. Nguồn nondeterminism chính
- **Có bằng chứng nondeterminism dù seed=42 + temp=0.2** (2/20 output khác).
- Khả năng chính: GPU/runtime nondeterminism của llama.cpp hoặc sampling non-greedy (temp 0.2) kết hợp server-side params.
- Không phải prompt/config/model/evaluator drift.

## F. Thay đổi code
- `local_llm.py`: gửi `seed` khi `LOCAL_SEED` env được set (optional, không ảnh hưởng default).
- `config.py`: expose `local_seed`, `geometry_solver_enabled`, `temperature`, `max_output_tokens` trong `runtime_config()`.
- `evaluate_rag.py`: thêm `import os`; manifest bổ sung `sampling` + best-effort `server_props` snapshot.

## G. Test
- py_compile: PASS.
- Pytest subset: xem `reports/geometry_task07/05_test_report.md` / log thực thi.

## H. Artifact
- `reports/geometry_task07/00_environment_audit.md`
- `reports/geometry_task07/01_repeat_comparison.csv`
- `reports/geometry_task07/02_variance_analysis.md`
- `reports/geometry_task07/03_manifest_audit.md`
- `reports/geometry_task07/04_benchmark_reliability_policy.md`
- `reports/geometry_task07/05_test_report.md`
- `reports/geometry_task07/06_task071_final_report.md`
- Runs: `data/evaluation/runs/task071_repeat01_20261208/`, `task071_repeat02_20261208/`, `task071_repeat03_20261208/`

## I. Đề xuất TASK 07.2
1. Chạy repeat với `temperature=0` (greedy) để tách sampling nondeterminism vs GPU nondeterminism.
2. Ghi đầy đủ client sampling params (top_p/top_k/min_p/repeat_penalty) vào manifest và (nếu cần) truyền explicit vào payload.
3. Làm solver UNSUPPORTED taxonomy từ trace TASK 06 (69/73) trước khi mở rộng solver.
4. Sau khi benchmark ổn định hơn, mới chạy A/B solver/prompt có ý nghĩa thống kê.
