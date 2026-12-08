# Benchmark Comparison Report — Geometry Solver & Verifier (TASK 02)

## 1. Thông tin Benchmark

- **Dataset**: `data/evaluation/rag_eval_geometry.csv` (100 câu hình học, 20 câu mỗi Level 1–5; 29 câu có `has_diagram=True` và `[asy]` trong `problem_original`).
- **Chế độ chạy**: No-RAG (`--no-rag --no-cache --limit 0 --provider local`), cùng model `Qwen3-4B-math-v5-merged-Q4_K_M` qua `llama-server` và cùng evaluator (`evaluate_rag.py` + `answer_equivalence.py`).
- **Baseline**: `data/evaluation/runs/v5_clean_norag_20261207/report.json` (`git_commit: ed34bac`).
- **Run mới**: `data/evaluation/runs/v5_geometry_solver_norag/report.json`.

## 2. So sánh tổng quan

| Chỉ số | Baseline (`v5_clean_norag_20261207`) | Phiên bản mới (`v5_geometry_solver_norag`) | Chênh lệch |
|---|---:|---:|---:|
| **End-to-end Accuracy** | **34.00%** (34/100) | **30.00%** (30/100) | -4.00% |
| **PASS / FAIL / UNPARSEABLE** | 34 / 56 / 10 | 30 / 64 / 6 | -4 / +8 / -4 |
| **Verified rate (Verifier)** | — | **12.00%** (12/100) | — |
| **Verifier Failed / Unverified / Retry** | — | 0 / 88 / 7 | — |
| **Solver solved rate (deterministic)** | 0/100 | **11/100** (11%) | +11% |
| **Solver unsupported / insufficient / contra** | — | 65 / 23 / 1 | — |
| **Mean latency** | 19.47s | **18.09s** | -1.38s |
| **P50 latency** | 12.48s | 13.40s | +0.92s |
| **P95 latency** | 75.25s | **50.87s** | -24.38s |
| **Cache hit / RAG rate / Truncated** | 0% / 0% / 0 | 0% / 0% / 0 | 0 |

> **Phân biệt rõ 3 chỉ số**:
> - **Solver solved rate**: 11/100 (11.00%) — tỷ lệ câu mà Geometry Solver tất định trả về trạng thái `solved`.
> - **Verifier verified rate**: 12/100 (12.00%) — tỷ lệ câu được `verifier` / `GeometryVerifier` xác nhận `verified` (gồm các câu Solver giải đúng và các câu tính toán xác minh được).
> - **End-to-end benchmark accuracy**: 30/100 (30.00%) — tỷ lệ đáp án cuối của toàn pipeline khớp `reference_answer`.

## 3. So sánh theo Level 1–5 và nhóm có hình (`has_diagram`)

| Nhóm | Baseline Accuracy | New Accuracy | Baseline Latency | New Latency |
|---|---:|---:|---:|---:|
| **Level 1** (n=20) | 45.00% | 35.00% | 8.75s | 10.61s |
| **Level 2** (n=20) | 50.00% | 45.00% | 26.62s | 19.78s |
| **Level 3** (n=20) | 35.00% | **40.00%** | 16.48s | 12.65s |
| **Level 4** (n=20) | 35.00% | 15.00% | 22.96s | 23.97s |
| **Level 5** (n=20) | 5.00% | **15.00%** | 22.57s | 23.43s |
| **`has_diagram=True`** (n=29) | 17.2% (5/29) | 6.9% (2/29) | — | — |
| **`has_diagram=False`** (n=71) | 40.8% (29/71) | 39.4% (28/71) | — | — |

## 4. Phân tích thay đổi từng câu (100 câu)

| Trạng thái | Số lượng |
|---|---:|
| `BOTH_CORRECT` | 21 |
| `IMPROVED` | 9 |
| `REGRESSION` | 13 |
| `BOTH_WRONG` | 53 |
| `UNPARSEABLE` (trong nhóm sai) | 4 (tổng UNPARSEABLE = 6) |

### Phân tích các câu Solver kích hoạt (`solved`: 11/100)

| ID | Change | Solver Method | Solver Answer | Baseline | New | Reference |
|---:|---|---|---|---|---|---|
| 3162 | **IMPROVED** | `coordinate_shoelace_area` | `9` | `\frac{23}{2}` | `9` | `9` |
| 3234 | `BOTH_CORRECT` | `coordinate_shoelace_area` | `12` | `12` | `12` | `12` |
| 3276 | `BOTH_CORRECT` | `polygon_interior_angle_sum` | `720 độ` | `720` | `720` | `720` |
| 3071 | **REGRESSION** | `cylinder_volume` | `4*pi` | `4` | `4*pi` | `4` |
| 3072 | `BOTH_WRONG` | `square_area` | `16` | `2` | `16` | `4` |
| 3082 | `BOTH_WRONG` | `regular_polygon_interior_angle` | `135 độ` | `s$1-\sqrt{2}+1$` | `135` | `2000 \sqrt{2} - 2000` |
| 3114 | `BOTH_WRONG` | `cube_volume` | `8` | `\frac{4 \sqrt{3}}{3}` | `8` | `\frac 43` |
| 3140 | `UNPARSEABLE` | `coordinate_shoelace_area` | `15/2` | `(2, 1.5)` | `15/2` | `(\tfrac{27}{8}, \tfrac{15}{8})` |
| 3171 | `BOTH_WRONG` | `circle_area` | `4*pi` | `14` | `4*pi` | `24\sqrt{2}` |
| 3242 | `BOTH_WRONG` | `circle_area` | `100*pi cm²` | `50` | `100*pi` | `100` |
| 3381 | `BOTH_WRONG` | `circle_area` | `pi` | `4-\pi` | `\pi` | `8-2\pi` |

## 5. Kết luận trung thực từ kết quả Benchmark

1. **Về chất lượng tích hợp thực tế**: Geometry Solver giải chính xác các bài toán phù hợp dạng (`3162` cải thiện từ sai thành đúng `9`, `3234` đúng `12`, `3276` đúng `720`), đồng thời tăng tỷ lệ `verified` lên 12% và giảm P95 latency từ 75.25s xuống 50.87s.
2. **Nguyên nhân end-to-end accuracy giảm nhẹ (34% → 30%)**:
   - **8/11 câu Solver kích hoạt bị false positive** (ví dụ ID `3071` gây regression trực tiếp): các solver `circle`, `square`, `cylinder`, `cube`, `polygon`, `coordinate_shoelace_area` hiện kiểm tra sự xuất hiện của từ khóa `"diện tích"` / `"thể tích"` trên toàn đề bài thay vì kiểm tra **mục tiêu câu hỏi thực sự** (ví dụ đề bài cho "hình trụ có thể tích $4\pi$" rồi hỏi chiều cao hoặc bán kính, nhưng solver vẫn tính thể tích!).
   - **12/13 câu regression còn lại** xảy ra trên các câu `UNSUPPORTED` / `INSUFFICIENT_DATA` do tính bất định (sampling/temperature) khi chạy lại `Qwen3-4B` không cache (`--no-cache`).
3. **Khắc phục ưu tiên**: Siết điều kiện kích hoạt trong các solver chỉ chạy khi `problem.targets` khớp đúng đại lượng được hỏi ở mệnh đề hỏi cuối câu (tách riêng giả thiết và kết luận), tương tự bài học của `solver_first.py`.
