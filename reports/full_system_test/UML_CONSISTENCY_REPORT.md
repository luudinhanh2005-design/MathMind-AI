# UML CONSISTENCY REPORT — MathMind-AI V2

> Thời điểm: 2026-12-03

## 1. Tài liệu UML liên quan

- `docs/MATHMIND_V2_UPGRADE_REPORT.md`
- `docs/USE_CASE_CATALOG.md`
- `docs/ACTOR_CATALOG.md`
- `docs/V2_ARCHITECTURE_AUDIT.md`
- `docs/V2_IMPLEMENTATION.md`
- `ai_engine/orchestration/graph.py`, `nodes.py`, `conditions.py`, `state.py`

## 2. Kết quả kiểm tra consistency

- Use-case catalog đã được **reconcile** với trạng thái implement thực tế:
  - GOOD: 68; NEEDS IMPROVEMENT: 3; PARTIAL: 5; MISSING: 1; Tổng: 77.
  - Các UC "ĐÃ HOÀN THÀNH" cũ (UC-07, UC-49, UC-50, UC-55, UC-66, UC-67) đã chuyển sang
    **EXISTING – GOOD** với evidence mới.

## 3. Kiểm tra LLM orchestration vs code

- Graph V2: `prepare -> rag_retrieval -> math_tools -> local_solve -> evaluate_local`
  -> `verify -> format` (+ retry / cloud fallback).
- Node thực thi: `Nodes(pipeline)` trong `ai_engine/orchestration/nodes.py` — khớp diagram.

## 4. Kết luận

- UML/diagram và code nhất quán ở các node chính sau khi sửa context budget và auth guard.

## 5. Ghi chú mở

- `f(x)=...` parser chưa hỗ trợ dạng hàm với `=`, đã ghi limitation (engine_smoke dùng sympy_solve).
