# 02 — Variance Analysis (TASK 07.1)

## Thiết kế
- Subset cố định 20 câu (tái sử dụng TASK 06 A/B subset): `reports/geometry_task06/ab_subset_20.csv`
- 3 lần chạy: `task071_repeat01_20261208`, `task071_repeat02_20261208`, `task071_repeat03_20261208`
- Config giống nhau: model v5, local only, no-RAG, no-cache, workers=1, GEOMETRY_SOLVER_ENABLED=0, LOCAL_SEED=42, temperature client=0.2, top_p=0.9.

## Kết quả tổng
| Run | Accuracy | PASS | FAIL | UNPARSEABLE | Mean latency | P95 latency |
|---|---:|---:|---:|---:|---:|---:|
| repeat01 | 55.00% | 11 | 7 | 2 | 13.85s | 38.91s |
| repeat02 | 50.00% | 10 | 7 | 3 | 14.01s | 40.99s |
| repeat03 | 50.00% | 10 | 8 | 2 | 15.36s | 61.05s |
| Mean | 51.67% |  |  |  |  |  |
| Std (sample) | 2.89% |  |  |  |  |  |

## Stability (20 câu)
| Metric | Count | Rate |
|---|---:|---:|
| Verdict stable (cả 3 giống nhau) | 18 | 90% |
| Exact output stable | 18 | 90% |
| Normalized answer stable | 18 | 90% |
| Output changed but verdict same | 0 | 0% |
| Answer changed and verdict changed | 2 | 10% |

## Câu không ổn định
| Question ID | Run 1 | Run 2 | Run 3 | Ref | Pred run1 | Pred run2 | Pred run3 |
|---:|---|---|---|---|---|---|---|
| 3053 | PASS | FAIL | FAIL | 2\pi | 2\pi | \pi | \pi |
| 3375 | FAIL | UNPARSEABLE | FAIL | 20+\sqrt{2} | 18+2\sqrt{2} | rac{27\sqrt{3}}{2} | 18+2\sqrt{2} |

## Diễn giải
- Dù đã gửi `seed=42` và cố định client sampling (temp=0.2, top_p=0.9), vẫn có **2/20 câu (10%) không ổn định verdict** và **2/20 output khác nhau**.
- Accuracy dao động 50%-55% (mean 51.67%, sample std 2.89pp) trên cùng 20 câu.
- Có trường hợp cùng output normalized nhưng verdict khác? Không quan sát trong 2 câu này; cả 2 đều thay đổi output.
- Có câu output khác nhưng verdict không đổi? 0/20 trong lần này.

## Nguồn nondeterminism khả dĩ
1. **Runtime/GPU nondeterminism** (khả năng cao): llama.cpp GPU kernels / threading có thể không bit-identical dù seed cố định.
2. **Server-side sampling params không do client kiểm soát hoàn toàn**: client gửi temp/top_p/seed nhưng không gửi top_k/min_p/repeat_penalty/samplers; server dùng default.
3. **Sampling vẫn bật** (temperature 0.2 > 0) nên không phải greedy decode.
4. **Không phải prompt/config drift**: cùng prompt hash, cùng dataset hash, cùng model sha256, cùng config.
5. **Không phải evaluator drift**: evaluator deterministic trên cùng input; verdict đổi do output đổi.

## Giới hạn
- Chỉ 20 câu, 3 repeats. Không đủ để ước lượng variance cho full 100 câu.
- Chưa thử temperature=0 / greedy hoàn toàn.
- Chưa thử repeat với solver ON.
- Chưa cô lập được GPU nondeterminism vs sampling nondeterminism.
