# 24 — TASK 07.2 Final Report

## 1. Overall status
**COMPLETE**

Lý do: đã hoàn thành đủ Phase 0–8 theo spec (data audit, phân tích 64/64 câu lỗi, taxonomy, error dataset + quality check, geometry unsupported analysis, improvement plan, sampling stability rút gọn, regression tests, báo cáo). Không có thay đổi model/prompt/dataset/reference/evaluator/solver/verifier.

## 2. Data audit và run chính thức
- Run chính thức: `data/evaluation/runs/task06_trace_norag_nocache_20261208/`
- Dataset: `data/evaluation/rag_eval_geometry.csv` (100 câu, IDs khớp)
- Model: `Qwen3-4B-math-v5-merged-Q4_K_M.gguf` (SHA256 `cbae94b49845e2cb3c38c17862b3626d33812e1a95091816a1bd805ae44ca9f3`)
- Evaluator: `answer_equivalence.py` hiện tại (SHA256 `95b424a1...`), prompt version manifest `c9df9fa1`
- Kết quả run: **36 PASS / 59 FAIL / 5 UNPARSEABLE = 64 câu lỗi** (accuracy 36%)
- Không trộn TASK 07.1/07.2 (20-câu stability) vào error benchmark.
- Chi tiết: `reports/geometry_task07/16_task072_data_audit.md`

## 3. Error analysis (64 câu)

| Group | Primary count | %/64 | Ví dụ IDs |
|---|---:|---:|---|
| E. Geometry | 42 | 65.6% | 2960, 2965, 2998, 3021, 3037, 3046 |
| C. Mathematical Reasoning | 7 | 10.9% | 2996, 3153, 3248, 3258, 3268, 3372, 3418 |
| B. Mathematical Knowledge | 6 | 9.4% | 3046, 3083, 3148, 3188, 3190, 3218 |
| D. Calculation | 5 | 7.8% | 3019, 3081, 3082, 3249, 3275 |
| A. Question Understanding | 2 | 3.1% | 3111, 3416 |
| H. System/Infrastructure | 2 | 3.1% | 3005, 3434 |
| F/G | 0 | 0% | — |

- Model-side: 62/64. System-side: 2/64 (evaluator false negative `%`).
- Diagram-dependent: 29/64. Confidence HIGH/MEDIUM/LOW: 33/31/0. UNKNOWN primary: 0.

Chi tiết từng câu: `reports/geometry_task07/17_task072_error_analysis.md` và `data/evaluation/error_analysis/error_dataset.csv`.

## 4. First-error patterns
1. Đọc sai hình/quan hệ hình học (diagram) — phổ biến nhất (`3037,3058,3172,3211,3243,3278,3345,3367,...`).
2. Nhầm định lý/tâm: trực tâm/tâm ngoại tiếp (`3148`), trọng tâm (`3188`), trung tuyến tam giác vuông (`3035`), phân giác (`3366`).
3. Sai công thức hình học/khối: nón cụt (`3046,3190`), hộp/diện tích (`3111,3249`), thể tích (`3114`).
4. Chiến lược/suy luận sai: model hoá sai (`2996,3248`), bỏ sót trường hợp (`3153,3418,3372`), vi phạm điều kiện (`3258`).
5. Số học/đại số cục bộ: `3019,3081,3082,3275,3249`.
6. Evaluator normalization `%`: `3005,3434` (không phải lỗi model).

## 5. Error Dataset
- File: `data/evaluation/error_analysis/error_dataset.csv`
- Rows: 64 (59 FAIL, 5 UNPARSEABLE), 0 duplicate, 0 missing required fields.
- Schema: 23 cột bắt buộc + cột hỗ trợ (`primary_error_group`, `secondary_error_group`, `has_diagram`, `solver_status`, `latency_s`).
- Quality: PASS — `scripts/validate_error_dataset.py`; report `data/evaluation/error_analysis/error_dataset_quality_report.md`.
- `correct_answer == reference_answer` cho 64/64. Evidence trỏ về `predictions.csv#id=...`.

## 6. Geometry Solver UNSUPPORTED
- Đếm trực tiếp từ trace TASK 06: **UNSUPPORTED 69**, NOT_RUN 27, SOLVED 2, INSUFFICIENT_DATA 1, CONTRADICTORY 1. (Detected/executed 73, eligible 56).
- Promoted 2/100 (`3162,3234`, `coordinate_shoelace_area`, cả hai PASS), không regression.
- Failure type: 52 `unsupported_subtype`, 17 `target_extraction`.
- Taxonomy: Triangle 25, Solid 16, Circle 14, Quadrilateral 8, Polygon 3, Coordinate 3.
- Upper bound thực tế: tối đa 48 câu (45 FAIL + 3 UNPARSEABLE), vì 21 UNSUPPORTED đã PASS nhờ LLM.
- Hai subtype đề xuất (không triển khai): **A. Triangle cevian metrics** (`3035,3188,3218,3362`); **B. Polygon composite metrics** (`3082,3158,3375`).

Artifacts: `reports/geometry_task07/20_task072_geometry_unsupported.md`, `geometry_unsupported_analysis.csv`, `geometry_unsupported_summary.md`, `geometry_solver_candidates.md`.

## 7. Accuracy improvement priorities (top 5)
1. **Fix evaluator `%` normalization** (P1, Low cost, +2 câu đúng score) — task riêng, có test.
2. **Solver Candidate A (triangle cevian/inradius/orthocenter relations)** (P1, Med, +4–7 câu) — SymPy verify, feature flag.
3. **Solver/SymPy formulas cho solid/composite text-only** (`3046,3190,3249,3081,3019`) (P1, Med, +4–6 câu).
4. **Prompt/rule checklist cho constraint/target/case counting** (`3111,3416,3258,3418,3372,2996,3248`) (P2, Low-Med, +3–5 câu).
5. **Solver Candidate B (polygon composite)** (`3082,3158,3375`) (P2, Med-High, +2–3 câu).

RAG không bật global; diagram-dependent (29 câu) là hướng dài hạn.

## 8. Sampling stability (rút gọn)
- A (GPU, temp 0, seed 42): 35/35/35%, mean 35.00%, range 0pp, verdict stable 20/20, exact output stable 18/20.
- B (GPU, temp 0.2, seed 42): 55/50/50%, mean 51.67%, sample std 2.89pp, range 5pp, verdict stable 18/20.
- McNemar A vs B: 4 vs 1, p=0.375 (chưa có ý nghĩa thống kê).
- Kết luận: greedy ổn định verdict nhưng mode-collapse; temp 0 không bit-identical trên GPU. CPU comparison không chạy trong phase này (theo spec).

Artifact: `reports/geometry_task07/22_task072_sampling_stability.md`.

## 9. Code changes and tests
- Code production thay đổi: **không có** trong phase này.
- Script/data/report tạo mới: `scripts/build_task072_error_dataset.py`, `scripts/validate_error_dataset.py`, `scripts/summarize_task072_errors.py`, `scripts/build_task072_unsupported_analysis.py`, `data/evaluation/error_analysis/*`, `reports/geometry_task07/16-24*`, `tests/test_task072_error_dataset.py`.
- Tests: **100 PASS / 0 FAIL / 0 SKIP** (`_pytest_task072_phase7.xml`), gồm 7 test mới + 9 regression suites bắt buộc.
- Xác nhận thêm: 44 PASS/0/0 cho `test_task072_error_dataset.py + test_task072_benchmark.py + test_local_llm.py` (`_pytest_task072_phase7_extra.xml`).

## 10. Recommendation for TASK 08
1. Sửa evaluator `%` normalization (task riêng, không lẫn solver/model).
2. Khoá benchmark regime: temp 0.2, seed 42, 3 repeats, report mean±range+stability.
3. Triển khai Solver Candidate A + verifier gate + paired evaluation.
4. Thêm prompt checklist điều kiện/target/đếm trường hợp (đo trên subset trước).
5. Sau khi đo được gain thực, mới xem Candidate B và fine-tune v6.

## Limitations
- 29/64 câu phụ thuộc diagram; không có ảnh render trong artifact → confidence MEDIUM ở một số nhãn.
- `correct_method` là suy luận toán học dựa trên đề/đáp án, không phải proof formal.
- Không chạy lại 100-câu benchmark; không chạy CPU comparison phase 6.
- Không sửa evaluator/solver/prompt/model trong TASK 07.2.