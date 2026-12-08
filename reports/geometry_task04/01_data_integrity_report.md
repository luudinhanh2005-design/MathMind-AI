# 01 — Data Integrity Report

## Phạm vi
- Baseline: `data/evaluation/runs/v5_clean_norag_20261207/`
- TASK 03: `data/evaluation/runs/task03_v5_norag_nocache_20261208/`
- Dataset: `data/evaluation/rag_eval_geometry.csv`
- Ngày audit: 2026-12-08 (read-only)

## 1) Kiểm tra artifact
| Artifact | Tồn tại | Ghi chú |
|---|---|---|
| `v5_clean_norag_20261207/report.json` | Có | 4,679 bytes |
| `v5_clean_norag_20261207/predictions.csv` | Có | 134,830 bytes |
| `task03_v5_norag_nocache_20261208/report.json` | Có | 4,768 bytes |
| `task03_v5_norag_nocache_20261208/predictions.csv` | Có | 140,144 bytes |
| `data/evaluation/rag_eval_geometry.csv` | Có | 100 dòng |

**Kết luận:** đủ artifact để so sánh từng câu (baseline predictions có tồn tại).

## 2) Kiểm tra dataset / ID
- Dataset: n=100, `id` unique=100.
- Baseline predictions: n=100, `id` unique=100.
- TASK 03 predictions: n=100, `id` unique=100.
- Tập ID baseline == TASK 03 == dataset: **YES** (khớp hoàn toàn).

## 3) Cấu hình run (từ report.json)
| Trường | Baseline | TASK 03 | So sánh |
|---|---|---|---|
| run_id | `v5_clean_norag_20261207` | `task03_v5_norag_nocache_20261208` | Khác (đúng) |
| model_name | `Qwen3-4B-math-v5-merged-Q4_K_M` | `Qwen3-4B-math-v5-merged-Q4_K_M` | **Giống** |
| gguf_model_path | `D:\MathMind-AI\models\qwen3-4b-gguf\Qwen3-4B-math-v5-merged-Q4_K_M.gguf` | `E:\MathMind-AI\models\qwen3-4b-gguf\Qwen3-4B-math-v5-merged-Q4_K_M.gguf` | **Khác đường dẫn** (D: vs E:) |
| server.model id | `local` | `E:\MathMind-AI\models\qwen3-4b-gguf\Qwen3-4B-math-v5-merged-Q4_K_M.gguf` | Khác format (server trả path ở TASK 03) |
| server.size | `2491323904` | `2491323904` | **Giống** |
| server.ftype | `Q4_K - Medium` | `Q4_K - Medium` | **Giống** (Q4_K-Medium) |
| eval_csv | `data\evaluation\rag_eval_geometry.csv` | `data/evaluation/rag_eval_geometry.csv` | Cùng file (khác cách ghi path) |
| eval_csv_sha256 | `37f24dc5a7bf278b125152a3734e412868913fe04066fb2b227bd803f11b5c1f` | `37f24dc5a7bf278b125152a3734e412868913fe04066fb2b227bd803f11b5c1f` | **Giống hệt** |
| prompt_version | `c9df9fa1` | `c9df9fa1` | **Giống** |
| provider | `local` | `local` | Giống |
| workers | `1` | `1` | Giống |
| top_k | `8` | `8` | Giống |
| use_rag | `False` | `False` | Giống (False) |
| cache_hit_rate | `0.0` | `0.0` | Giống (0) |
| rag_rate | `0.0` | `0.0` | Giống (0) |
| git_commit | `ed34bac` | `unknown` | **Khác / TASK 03 unknown** |
| total_tokens | `94949` | `97409` | Khác (97,409 vs 94,949) |
| truncated | `0` | `0` | 0 / 0 |
| mean_latency | `19.47` | `20.25` | 19.47s / 20.25s (gần) |

## 4) Evaluator
| Trường | Baseline | TASK 03 |
|---|---|---|
| accuracy | 0.34 | 0.36 |
| legacy_accuracy | 0.34 | 0.34 |
| evaluator.pass/fail/unparseable | 34/56/10 | 36/51/13 |
| evaluator.methods | {'numeric': 56, 'exact': 33, 'unparseable': 7, 'empty': 3, 'list': 1} | {'numeric': 51, 'exact': 33, 'unparseable': 13, 'symbolic': 2, 'list': 1} |
| evaluator_corrections | 0 | 2 |
| evaluator_regressions | 0 | 0 |

**Quan sát:** TASK 03 có `evaluator_corrections=2` và `legacy_accuracy` vẫn 34%. Điều này cho thấy +2 PASS so với legacy đến từ evaluator mới, không phải từ model giải đúng hơn. Đồng thời FAIL giảm 5 nhưng UNPARSEABLE tăng 3 (net -2) và PASS tăng 2 — cần xem diff theo ID.

## 5) Tính hợp lệ so sánh
- **Có thể so sánh trực tiếp theo ID** (cùng dataset, cùng 100 ID, cùng prompt, cùng model name/size/ftype, cùng no-RAG/no-cache/local).
- **Caveat A (đường dẫn model):** baseline path `D:\...` vs TASK 03 `E:\...`. Cùng tên + cùng size + cùng ftype => khả năng cao cùng file model, nhưng **không có hash file GGUF** để chứng minh 100%. Ghi nhận: *rủi ro thấp, chưa chứng minh tuyệt đối*.
- **Caveat B (git_commit unknown ở TASK 03):** không truy vết chính xác code runtime. Workspace hiện tại có code geometry (TASK 03) — có khả năng TASK 03 chạy trên code khác baseline (ed34bac). Đây là confounder quan trọng.
- **Caveat C (nondeterminism LLM):** cùng model/prompt nhưng LLM local có thể cho output khác giữa các lần chạy (sampling/runtime). Diff PASS/FAIL có thể bao gồm biến động stochastic.
- **Caveat D (evaluator khác hành vi một phần):** TASK 03 có `symbolic:2` method và `unparseable:13` (baseline `unparseable:7`). Evaluator/normalization có khác biệt hành vi.

## 6) Kết luận integrity
- Dữ liệu so sánh: **HỢP LỆ để diff theo ID**, với các caveat A-D.
- Không được kết luận "TASK 03 cải thiện accuracy thực chất" chỉ từ 34% -> 36%.
- Không được gán nguyên nhân regressions cho code TASK 03 khi chưa loại trừ nondeterminism.
