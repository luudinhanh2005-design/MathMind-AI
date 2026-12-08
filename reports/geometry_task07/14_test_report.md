# 14 — Test Report (TASK 07.2)

## 1. Môi trường

| Trường | Giá trị |
|---|---|
| Python | 3.12.10 (`.venv`) |
| OS | Windows 10 Home 10.0.19045 |
| Ngày chạy | 2026-12-08 (local, UTC+7) |
| PYTHONPATH | `E:\MathMind-AI` |
| Lệnh | `python -m pytest <10 suites> -q --tb=short --junitxml=reports/geometry_task07/_pytest_task072.xml` |

## 2. Kết quả tổng

| Chỉ số | Giá trị |
|---|---:|
| Tổng test | **112** |
| Passed | **112** |
| Failed | **0** |
| Errors | **0** |
| Skipped | **0** |
| Thời gian | 39.87 s |
| Exit code | 0 |

Nguồn số liệu: `reports/geometry_task07/_pytest_task072.xml`. Trong môi trường này pytest không in dòng summary ra file redirect (chỉ có progress), nên số liệu được lấy từ JUnit XML thay vì đếm dấu chấm.

## 3. Phân bố theo suite

| Suite | Số test | Kết quả |
|---|---:|---|
| `tests/test_task072_benchmark.py` | 19 | PASS |
| `tests/test_answer_equivalence.py` | 25 | PASS |
| `tests/test_answer_equivalence_task05.py` | 6 | PASS |
| `tests/test_math_utils.py` | 10 | PASS |
| `tests/test_geometry_solver.py` | 8 | PASS |
| `tests/test_geometry_verifier.py` | 6 | PASS |
| `tests/test_pipeline.py` | 25 | PASS |
| `tests/test_v2_orchestration.py` | 4 | PASS |
| `tests/test_v2_cloud_fallback.py` | 7 | PASS |
| `tests/test_rag_context_budget.py` | 2 | PASS |

## 4. Test mới cho TASK 07.2

Trong `tests/test_task072_benchmark.py`:

### Sampling
1. `test_sampling_overrides_read_env` — đọc đúng `LOCAL_TEMPERATURE/TOP_P/TOP_K/MIN_P/REPEAT_PENALTY/SEED`.
2. `test_sampling_overrides_ignore_unset` — biến rỗng không tạo override.
3. `test_payload_contains_explicit_sampling` — payload gửi đúng giá trị tường minh.
4. `test_payload_does_not_send_seed_when_unset` — không gửi `seed` khi chưa cấu hình.
5. `test_payload_keeps_backward_compatible_temperature` — không phá default temp 0.2/top_p 0.9.

### Manifest
6. `test_manifest_start_and_finalize` — start → finalize, duration, result.
7. `test_manifest_missing_fields_do_not_crash` — manifest thiếu dữ liệu vẫn ghi được.
8. `test_git_info_is_unknown_or_valid_hash` — không bịa hash.
9. `test_hardware_info_has_os` — có snapshot OS/CPU/GPU.
10. `test_utc_iso_format` — định dạng UTC.
11. `test_manifest_records_effective_and_provider_sampling` — tách sampling thực tế khỏi config provider.
12. `test_finalize_separates_explicit_and_inherited_sampling` — phân biệt tham số gửi tường minh và default server (greedy regime).
13. `test_mark_interrupted_marks_running_once` — crash marker chỉ đổi `running` → `interrupted`, không đè `completed`.

### Taxonomy
14. `test_taxonomy_covers_all_unsupported_records` — 69/69 ID, không trùng.
15. `test_taxonomy_primary_categories_are_valid` — nhãn hợp lệ.
16. `test_taxonomy_does_not_mark_unsupported_as_solved` — không gán sai trạng thái.
17. `test_taxonomy_matches_known_counts` — 69 UNSUPPORTED, 2 solved từ trace.
18. `test_taxonomy_failure_type_derived_from_trace_fallback` — 52 subtype / 17 target extraction khớp `fallback_reason`.
19. `test_taxonomy_candidate_selection_is_consistent` — 7 câu ứng viên đều eligible, FAIL, không diagram.

## 5. Kiểm tra biên dịch

```text
python -m py_compile local_llm.py config.py evaluate_rag.py benchmark_manifest.py scripts/analyze_task072_determinism.py
```

Kết quả: PASS (exit 0).

## 6. Chạy benchmark thật

- 3 run greedy GPU: `task072_greedy_repeat01/02/03_20261208` — hoàn tất, 20/20 câu, 0 lỗi.
- 3 run CPU: `task072_cpu_repeat01/02/03_20261208` — xem trạng thái trong `11/12`; nếu chỉ hoàn tất một phần, ghi rõ `PARTIAL`, không đánh dấu pass giả.
- Không có run nào ghi đè artifact TASK 01–07.1.

## 7. Những gì không được test

- Không test live llama-server trong unit suite (tránh phụ thuộc server/GPU); server được kiểm tra riêng ở `07_task072_environment_audit.md` và manifest.
- Không test tính deterministic của GPU ở mức token; chỉ đo qua 3 repeat end-to-end.
- Không test crash bằng kill -9 (atexit không chạy trong trường hợp đó); chỉ test process exit thông thường/exception.
- Không test `--workers > 1`; manifest sampling snapshot có thể bị race trong trường hợp đó.

## 8. Kết luận

- Không có regression trong 112 test thuộc evaluator, solver, verifier, pipeline, V2 orchestration/fallback, RAG budget.
- Các test mới bao phủ đúng ba trụ cột TASK 07.2: sampling tường minh, manifest reliability, taxonomy.
- Không có test fail hoặc skip; không có test nào bị vô hiệu hoá để “cho qua”.
