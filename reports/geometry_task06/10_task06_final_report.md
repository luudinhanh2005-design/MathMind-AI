# 10 — TASK 06 Final Report

## A. Tổng quan
- Trạng thái: **PARTIAL**
- Hoàn thành: Phase 0, Phase 1, Phase 2, Phase 3, Phase 5 (audit), Phase 6 (A/B subset 20), Phase 7, Phase 8 (regression subset), reports.
- Chưa hoàn thành đầy đủ: Phase 4 prompt A/B subset (NOT RUN), Phase 6 full 100 A/B (NOT RUN), full pytest suite toàn repo (chỉ chạy subset liên quan 163 passed), repeat deterministic 2x.

## B. Benchmark mới
| Metric | TASK 03 | TASK 06 |
|---|---:|---:|
| Accuracy | 36.00% | 36.00% |
| PASS | 36 | 36 |
| FAIL | 51 | 59 |
| UNPARSEABLE | 13 | 5 |
| Mean latency | 20.25s | 20.5s |
| P95 latency | ~75s (baseline cũ) | 48.96s |

So sánh hợp lệ về model/config (v5, no-RAG, no-cache, local, 100 câu). Delta accuracy = 0; FAIL/UNPARSEABLE thay đổi một phần do evaluator/format/nondeterminism.

## C. Geometry Solver Contribution (TASK 06 full run, có trace)
- Geometry detected: 73/100
- Solver invoked: 73/100
- Solver eligible (true): 56/73
- SOLVED: 2/73
- VERIFIED: 2
- FAILED verify: 1
- UNSUPPORTED: 69
- Promoted: 2/100 (2%)
- Promoted & PASS: 2 (ids 3162 L4, 3234 L2, cả hai `coordinate_shoelace_area`)
- Promoted & FAIL: 0

A/B subset 20 (ON vs OFF): ON 8/20, OFF 12/20. Nhưng 4 khác biệt đều **không promoted** ở ON => do LLM nondeterminism, không phải solver. Không có bằng chứng solver gây regression.

## D. Root Cause (chính)
1. **Mathematical reasoning sai** (phần lớn 59 FAIL): model tính/suy luận sai. Ví dụ nhiều câu L4/L5 lệch giá trị lớn.
2. **Diagram/geometry relation dependence**: nhiều câu có hình/quan hệ hình học; model text-only suy luận sai.
3. **Solver coverage gần như 0**: 69/73 invoked là UNSUPPORTED; chỉ 2 solved/promoted.
4. **UNPARSEABLE giảm còn 5**: 1 refusal (3104), 1 symbolic no-final-answer (3268), 3 parse-fail-nhưng-đáp-án-sai (3114,3140,3337).
5. **Nondeterminism run-to-run**: A/B subset cho thấy 4/20 đổi verdict dù solver không can thiệp.

## E. Thay đổi code
- `rag_pipeline.py`: thêm env toggle `GEOMETRY_SOLVER_ENABLED` (default ON) để A/B; giữ logic solver/promotion không đổi.
- `config.py`: thêm `GEOMETRY_SOLVER_ENABLED` default ON.
- `scripts/analyze_task06_run.py`: phân tích trace/contribution.
- `reports/geometry_task06/*`: báo cáo.

## F. Test
- Passed: 163 (subset liên quan geometry/evaluator/pipeline/v2). Exit code 0.
- Failed: 0.
- Regression: không quan sát trong subset đã chạy.
- Benchmark: run full 100 hợp lệ (manifest có).

## G. Kết luận
1. **Geometry Solver có thực sự cải thiện accuracy không?** Chưa chứng minh cải thiện tổng thể. Có 2 câu promoted đúng (coordinate_shoelace_area) và 0 promoted sai, nhưng đóng góp quá nhỏ (2%).
2. **Solver có tác dụng với nhóm bài nào?** Hiện chỉ thấy `coordinate_shoelace_area` (2/2 đúng). Các nhóm khác hầu như UNSUPPORTED.
3. **Lỗi lớn nhất nằm ở Model, Solver hay Evaluator?** **Model/reasoning** là lớn nhất. Solver chủ yếu không cover. Evaluator có 1 bug đã sửa (mbox) và vài parse limitation nhưng không phải nguyên nhân chính.
4. **Có nên mở rộng Solver không?** Có, nhưng rất chọn lọc theo subtype có dữ liệu/guard rõ; phải có A/B deterministic. Không mở rộng đại trà.
5. **Có nên train Qwen3-4B v6 không?** Chưa vội. Cần ổn định benchmark deterministic + giảm nondeterminism + thử prompt/parse trước. Train là P2 nếu L4-L5 vẫn thấp sau P0/P1.
6. **TASK 07 nên tập trung vào đâu?** Deterministic benchmark/A/B + solver coverage cho 1-2 subtype có bằng chứng + taxonomy UNSUPPORTED + prompt format experiment.

## H. Artifact
- `reports/geometry_task06/00_environment_audit.md`
- `reports/geometry_task06/01_benchmark_report.md`
- `reports/geometry_task06/02_question_solver_contribution.csv`
- `reports/geometry_task06/02_solver_trace_summary.json`
- `reports/geometry_task06/03_unparseable_root_cause.csv`
- `reports/geometry_task06/04_fail_root_cause.csv`
- `reports/geometry_task06/05_prompt_experiment.md`
- `reports/geometry_task06/06_latex_parser_audit.md`
- `reports/geometry_task06/06_latex_parser_tests.md`
- `reports/geometry_task06/07_solver_ab_test.md`
- `reports/geometry_task06/07_solver_ab_subset20_compare.csv`
- `reports/geometry_task06/08_level_analysis.md`
- `reports/geometry_task06/09_improvement_roadmap.md`
- `reports/geometry_task06/10_task06_final_report.md`
- Run: `data/evaluation/runs/task06_trace_norag_nocache_20261208/` (report/predictions/manifest)
- Run OFF subset: `data/evaluation/runs/task06_solver_off_subset20_20261208/`
