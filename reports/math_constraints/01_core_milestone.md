# Math Constraints — Mốc 1: Core, Parser, Đại số & Điểm nối

Ngày: 2026-12-11
Phạm vi: `math_constraints/` + điểm nối tối thiểu vào engine/verifier/pre-solve.

## 1. Nguyên tắc an toàn đã áp dụng

- Mặc định `UNKNOWN`; chỉ trả `FAIL` khi chắc chắn vi phạm.
- Chỉ kiểm tra **đáp án cuối cùng**, không quét biến phụ trung gian.
- Bỏ qua kiểm tra giá trị đơn lẻ với câu hỏi dạng "tìm m", "tìm tham số",
  "tập nghiệm", "khoảng/đoạn", "biện luận" (`CTX-00`).
- Không tự sửa đáp án của solver/LLM. Khi vi phạm, chỉ gắn cờ
  `certain=False` / `verification.status=failed` kèm lý do.
- Giới hạn thời gian là **soft deadline** (mặc định 15ms/biểu thức), không
  phải hard-kill: Windows không kill được thread SymPy đang chạy. Quá hạn sẽ
  bỏ qua `simplify`, fallback số học hoặc `UNKNOWN`.
- Không thay đổi model/GGUF, prompt production, dataset, đáp án tham chiếu,
  evaluator hay `.env`.

## 2. Package mới

`math_constraints/`

| File | Nội dung |
| --- | --- |
| `status.py` | `Status`, `ConstraintResult`, `ConstraintReport`, helper PASS/FAIL/UNKNOWN, merge report |
| `parser.py` | Chuẩn hoá LaTeX, parse biểu thức an toàn, `TimeBudget`, trích `\boxed{}`, trích phương trình, parse nghiệm (kể cả `i` → `I`) |
| `context.py` | Phân loại đại lượng, nhận diện câu hỏi tham số, trích khoảng điều kiện |
| `domain.py` | `check_answer`, DOM-05/06/07, EXO-02 |
| `roots.py` | `check_roots`, DOM-01..04, EXO-01..03 |
| `pre_solve.py` | `check_pre_solve`, GEO-01 cho tam giác có đúng 3 cạnh số |
| `__init__.py` | 4 API công khai + `validate_geometry_spec` (GEO-08) |

### API công khai

```python
from math_constraints import (
    check_pre_solve, check_roots, check_answer, validate_geometry_spec,
)
```

### Rule đã có

- `DOM-01` mẫu thức khác 0
- `DOM-02` căn bậc chẵn
- `DOM-03` logarit (biểu thức + cơ số)
- `DOM-04` tan/cot xác định
- `DOM-05` xác suất/phần trăm
- `DOM-06` độ dài/số đếm dương
- `DOM-07` sin/cos trong `[-1; 1]`
- `EXO-01` thế nghiệm vào phương trình gốc
- `EXO-02` nghiệm phức trên bài số thực
- `EXO-03` nghiệm ngoài khoảng đề cho
- `GEO-01` bất đẳng thức tam giác (pre-solve, chỉ khi đủ 3 cạnh số)
- `GEO-08` toàn vẹn tham chiếu điểm trong spec vẽ hình
- `CTX-00`, `ANS-00`, `ROOT-00`, `VAR-00` cho các trường hợp không đủ dữ kiện

## 3. Điểm nối

### `ai_engine/math_tools/engine.py`

- `MathToolResult` có thêm `constraint_violations`.
- `_apply_constraint_guards()` chạy `check_answer` + `check_roots` trên kết quả
  `solve_algebra`.
- Nếu vi phạm: `certain=False`, giữ nguyên `answer` gốc để debug; pipeline có
  thể chuyển sang bước xác minh/fallback thay vì dùng ngay.

### `verifier.py` (RAG verifier)

- `VerificationResult` có thêm `constraint_results`.
- `_apply_constraint_checks()` chạy sau SymPy.
- Vi phạm chắc chắn → `status=failed`, `method` thêm hậu tố `+constraints`.
- `to_dict()` chỉ thêm `constraint_results` khi có dữ liệu, giữ tương thích
  ngược với test cũ.

### `ai_engine/geometry/verifier.py` + `schemas.py`

- `GeometryVerificationResult` có thêm `constraint_results`.
- Kiểm tra ràng buộc ở bước cuối trước khi trả `VERIFIED`.
- Vi phạm → `FAILED` kèm danh sách rule.

### `rag_pipeline.py`

- Cổng pre-solve chạy trước cache/retrieval/LLM.
- Khi `check_pre_solve` trả `FAIL`: trả ngay câu trả lời
  "Không tồn tại hình thỏa mãn dữ kiện đề bài." với
  `provider="math_constraints"`, `model="pre_solve"`, 0 token.
- Hiện chỉ kích hoạt với tam giác có đúng 3 độ dài cạnh số và vi phạm
  bất đẳng thức tam giác.

## 4. Kiểm thử

- Test mới: `tests/test_math_constraints.py` — **32 passed**.
  - PASS/FAIL/UNKNOWN cho status/report.
  - Context: độ dài, tọa độ, tham số, khoảng, góc giữa hai đường.
  - Parser: LaTeX, `\boxed{}` lồng ngoặc, bỏ bất đẳng thức khi trích phương trình.
  - Domain: DOM-05/06/07, EXO-02, skip câu tham số.
  - Roots: DOM-01, DOM-02, EXO-01, EXO-02, EXO-03.
  - Pre-solve: GEO-01.
  - Spec: GEO-08.
  - Điểm nối engine + RAG verifier.
- Nhóm liên quan (constraints, verifier, RAG, math tools, solver_first):
  **85 passed**.
- Toàn bộ `tests/`: **3 failed**, đều là test cũ phụ thuộc `.env`, không liên
  quan tới thay đổi này:
  - `test_llm_client.py::test_default_auto_order_includes_gemini_first`
    (kỳ vọng có `mistral`/`cloudflare`, nhưng `.env` đặt `groq,gemini,local`).
  - `test_v2_api.py::test_ai_settings_has_no_secret`
    (kỳ vọng chế độ local-first, nhưng `.env` đặt `AI_MODE=cloud_first`).
  - `test_v2_api.py::test_providers_endpoint_hides_keys`
    (kỳ vọng local là primary, nhưng cloud-first khiến local là fallback).

## 5. Chưa làm / giới hạn

- Chưa có `geometry_rules.py` cho GEO-02, GEO-04..07, GEO-09.
- Chưa có `algebra_rules.py` (ALG-01/02) và `optimize.py` (OPT-01).
- Chưa có bộ benchmark 60 câu bẫy và báo cáo false-reject/latency.
- Chưa thêm field `constraint_violations` vào schema backend và cảnh báo UI.
- Pre-solve cố ý rất hẹp để tránh chấm oan; các dạng hình học khác vẫn để
  LLM/solver xử lý.

## 6. Bước tiếp theo đề xuất

1. Bổ sung `geometry_rules.py` (GEO-02, 04..07, 09) + unit test 3 trạng thái.
2. Tạo bộ 60 câu bẫy và script đo bắt lỗi / false-reject / latency.
3. Thêm `constraint_violations` vào response schema và hiển thị cảnh báo nhỏ
   trên `Solver.tsx` (không đổi layout).
4. Chỉ sau khi benchmark đạt ngưỡng mới cân nhắc bật retry/fallback tự động.
