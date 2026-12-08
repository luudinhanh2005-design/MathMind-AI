# 01 — Benchmark Report (TASK 06)

## Run
- Run ID: `task06_trace_norag_nocache_20261208`
- Dataset: `data/evaluation/rag_eval_geometry.csv` (sha256 `37f24dc5a7bf278b125152a3734e412868913fe04066fb2b227bd803f11b5c1f`)
- Model: `Qwen3-4B-math-v5-merged-Q4_K_M.gguf` (sha256 `cbae94b49845e2cb3c38c17862b3626d33812e1a95091816a1bd805ae44ca9f3`)
- Server: `http://127.0.0.1:8381` (Q4_K-Medium, n_ctx 12288)
- Config: no-RAG, no-cache, local only, workers=1, top_k=8, Geometry Trace ON
- Prompt version: `c9df9fa1`
- Git commit: `unknown` (git not in PATH)

## Kết quả
| Metric | Value |
|---|---:|
| Questions | 100 |
| PASS | 36 |
| FAIL | 59 |
| UNPARSEABLE | 5 |
| Accuracy | 36.00% |
| Legacy accuracy | 35.00% |
| Evaluator corrections | 1 |
| Mean latency | 20.5s |
| P50 latency | 14.39s |
| P95 latency | 48.96s |
| Total tokens | 96,578 |
| Truncated | 0 |
| RAG rate | 0% |
| Cache hit | 0% |

## Theo Level
| Level | n | PASS | Accuracy | Mean latency |
|---|---:|---:|---:|---:|
| Level 1 | 20 | 11 | 55% | 11.9s |
| Level 2 | 20 | 10 | 50% | 22.7s |
| Level 3 | 20 | 8 | 40% | 16.2s |
| Level 4 | 20 | 6 | 30% | 17.8s |
| Level 5 | 20 | 1 | 5% | 33.9s |

## So sánh (cùng điều kiện tương đương: v5, no-RAG, no-cache, local)
| Metric | Baseline v5_clean | TASK 03 | TASK 06 (trace) |
|---|---:|---:|---:|
| Accuracy | 34% | 36% | 36% |
| PASS | 34 | 36 | 36 |
| FAIL | 56 | 51 | 59 |
| UNPARSEABLE | 10 | 13 | 5 |
| Legacy accuracy | 34% | 34% | 35% |
| Mean latency | 19.47s | 20.25s | 20.5s |

Ghi chú: delta nhỏ nằm trong biến động run-to-run đã quan sát (TASK 04/05). Không kết luận cải thiện/thoái hóa do code.
