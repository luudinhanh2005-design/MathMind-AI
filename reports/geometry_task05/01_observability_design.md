# 01 — Geometry Observability Design (TASK 05)

## Mục tiêu
Thêm observability per-question cho Geometry path mà không đổi logic solver/routing/verifier.

## Điểm tích hợp (đã đọc code thực tế)
- `rag_pipeline.py` — `RAGPipeline.answer()` (đường benchmark `evaluate_rag.py` dùng).
- `evaluate_rag.py` — ghi thêm `geometry_trace` vào mỗi row predictions và tạo `manifest.json`.

Không thay đổi `ai_engine/orchestration/nodes.py` (LangGraph path) ngoài phạm vi cần thiết; benchmark mục tiêu dùng RAGPipeline path.

## Schema trace (per question)
| Field | Kiểu | Nguồn |
|---|---|---|
| geometry_detected | bool | `analyze_question().question_type == "geometry"` |
| question_type | string | analyzer |
| parser_status | string | `GeometryProblem.status` |
| target_relation | string | target_extractor first target |
| target_confidence | float/null | target_extractor |
| solver_eligible | bool/null | target_extractor eligibility |
| eligibility_reason | string | target_extractor reason |
| selected_solver | string | `GeometrySolution.method` |
| solver_executed | bool | solver called |
| solver_status | string | `GeometrySolution.status` |
| solver_result | string (truncated) | final_answer/exact_expr |
| verifier_status | string | `GeometryVerificationResult.status` |
| verifier_reason | string (truncated) | verifier detail |
| solver_promoted | bool | có inject reference answer cho LLM hay không |
| final_source | string | `GEOMETRY_SOLVER_REFERENCE` / `LOCAL_LLM` |
| fallback_reason | string | lý do không promote |
| elapsed_ms | float | thời gian block geometry |

## Hành vi
- Trace được khởi tạo mặc định an toàn (`NOT_RUN`/false).
- Chỉ populate khi đi vào geometry solve path (`mode==solve`, no det_result, no prefetched tool, question_type geometry).
- Không đổi điều kiện promote: vẫn `SOLVED + VERIFIED + target_ok`.
- Exception trong block geometry vẫn bị catch như trước; trace ghi `fallback_reason=exception:*`.
- Không ghi prompt/API key.

## Lưu predictions
- `evaluate_rag.py` thêm cột `geometry_trace` (JSON string) cho mỗi row.
- Run cũ không có cột này (không truy hồi lịch sử).

## Manifest
- `evaluate_rag.py` ghi `manifest.json` trong run dir (dataset sha256, model path/name/server/size/mtime/sha256 best-effort, code commit, config, args, python/platform, created_at).
