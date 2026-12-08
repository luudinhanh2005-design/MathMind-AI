# 06 — Geometry Solver Audit

## Phạm vi audit (read-only)
Đã đọc các module:
- `ai_engine/geometry/__init__.py`
- `ai_engine/geometry/schemas.py`
- `ai_engine/geometry/parser.py` (đầu file + cấu trúc)
- `ai_engine/geometry/target_extractor.py` (đầu file + logic chính)
- `ai_engine/geometry/asy_parser.py` (có tồn tại)
- `ai_engine/geometry/verifier.py` (đầu file + logic chính)
- `ai_engine/geometry/solvers/*.py` (multistep + các solver chuyên biệt)
- `ai_engine/orchestration/nodes.py` (điểm gọi geometry)
- `rag_pipeline.py` (điểm gọi geometry)

## 1) Kiến trúc thực tế
Pipeline benchmark (`evaluate_rag.py` -> `RAGPipeline.answer()`) có 2 cơ chế liên quan geometry:
1. **Solver-first reference (rag_pipeline.py ~565-610):** nếu `mode==solve`, thử SymPy solver-first; nếu chưa có, thử math tool; nếu vẫn chưa có và `question_type==geometry` thì gọi `GeometryParser().parse()` -> `GeometrySolver().solve()` -> `GeometryVerifier().verify()`. Nếu `SOLVED + VERIFIED + target_ok` thì inject `det_result` làm `reference_answer` cho LLM. **LLM vẫn sinh đáp án cuối** (không bypass LLM).
2. **LangGraph nodes (`ai_engine/orchestration/nodes.py`):** có `_geometry_tools` và `verify` node cũng gọi parser/solver/verifier; dùng trong graph flow (không phải đường chạy benchmark evaluate_rag.py).

=> Geometry solver có thể ảnh hưởng benchmark gián tiếp (qua reference answer), nhưng không có log per-question cho biết nó có kích hoạt hay không trong 2 run.

## 2) Đánh giá từng thành phần

| Thành phần | Quan sát từ code | Điểm mạnh | Rủi ro / hạn chế | Bằng chứng |
|---|---|---|---|---|
| Parser (`parser.py`) | Rule-based tiếng Việt + LaTeX cleanup; parse Asy qua `parse_asy`; trích object/given/relation/target; set `INSUFFICIENT_DATA/CONTRADICTORY`. | Có guard chống tự bịa dữ kiện; hỗ trợ polygon/solid/object cơ bản. | Rule-based dễ miss dạng câu phức tạp/diễn đạt khác; không có log kích hoạt trên benchmark. | Code đọc trực tiếp. |
| Target Extractor (`target_extractor.py`) | Tách clause hỏi cuối câu; nhận diện proof/multi-target; detect relation (area/volume/angle/length/coordinate...); confidence; eligibility. | Có guard proof/multi-target/confidence thấp; tránh nhầm given dimension với target. | Heuristic regex; có thể bỏ sót mục tiêu phức tạp hoặc nhầm target trong câu dài. | Code đọc trực tiếp. |
| Solver Router (`solvers/multistep.py`) | `_is_solver_eligible` + `_solution_matches_target` + thử lần lượt coordinate/circle/polygon/triangle/quadrilateral/solid; budget timeout/steps. | Có target-eligibility và target-match guard (đúng hướng TASK 03). | Chỉ hỗ trợ dạng hình học cơ bản có dữ kiện rõ; bài diagram/word-problem/multi-step reasoning thường không vào được. | Code đọc trực tiếp. |
| Geometry Solvers | Các solver chuyên biệt cho triangle/quadrilateral/circle/polygon/coordinate/solid. | Deterministic khi đủ dữ kiện. | Phủ hẹp; nhiều bài Level 4-5 cần suy luận hình học nhiều bước, không chỉ công thức. | Danh sách module có thật. |
| Verifier (`verifier.py`) | So khớp solver answer với LLM answer (`answer_equivalence` + sympy); kiểm tra match target/method; trả VERIFIED/FAILED/UNVERIFIED. | Có nhiều guard; không tự ý claim verified khi thiếu dữ kiện. | Dễ UNVERIFIED (đúng như benchmark: 95 unverified). Không chứng minh đáp án LLM đúng với đề, chỉ kiểm tra tính nhất quán nhất định. | Code + kết quả run (verified 5). |
| Asy Parser (`asy_parser.py`) | Có module. | Có đường xử lý diagram Asy. | Dataset benchmark hiện tại không cung cấp asy_code; `has_diagram` chỉ là cờ. INSUFFICIENT_EVIDENCE về hiệu quả trên 100 câu này. | Module tồn tại; không có trace run. |
| LangGraph integration | Nodes gọi geometry tools/verify. | Có cơ chế fallback/verification có cấu trúc. | Benchmark dùng `RAGPipeline.answer()` path, không phải full graph path. | nodes.py đọc trực tiếp. |

## 3) Solver có đang giúp hay cản trở? (dựa trên bằng chứng hiện có)
- **Không có bằng chứng solver gây regressions hàng loạt** trong run này: regressions nhìn như nondeterminism LLM (6 câu), không thấy pattern "solver ép đáp án sai".
- **Không có bằng chứng solver cải thiện accuracy**: +2 PASS không quy được cho solver (không trace). 
- **Solver có thể đang "đứng ngoài" phần lớn benchmark** vì: (a) bài hình học nhiều câu là word/diagram reasoning, thiếu dữ kiện có cấu trúc cho solver deterministic; (b) path solver chỉ inject reference khi SOLVED+VERIFIED+target_ok — điều kiện chặt.
- Kết luận an toàn: **Geometry solver hiện trung tính/không chứng minh được tác động** trên benchmark này. Cần log per-question (`solver_called`, `solver_status`, `reference_injected`) để kết luận chắc.

## 4) False-positive risk
- Đã có guard target_extractor/solver_eligibility/target_match (TASK 03). Rủi ro false-positive thấp hơn trước, nhưng vẫn có khi parser nhận sai relation/object từ câu phức tạp.
- Verifier chỉ VERIFIED khi match target + checks; benchmark cho thấy chỉ 5 verified/100 => guard đang thận trọng.

## 5) Khuyến nghị audit tiếp
- Thêm trường log per question: `geometry_parser_status`, `target_relation`, `solver_eligible`, `solver_status`, `solver_method`, `reference_answer_injected` (chỉ log, không đổi đáp án).
- Chạy benchmark A/B có log này (cùng v5, no-RAG) để biết solver thực sự cover bao nhiêu câu.
