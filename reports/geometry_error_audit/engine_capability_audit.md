# Engine Capability Audit — Đánh giá thực tế các module

Nguồn: Source code tại `D:\MathMind-AI\` và kết quả benchmark.

---

## 1. Geometry Solver (`solver_first.py`)

| Tiêu chí | Trạng thái | Chi tiết |
|---|---|---|
| Tồn tại source code | ✅ Có | `solver_first.py` có class/hàm `try_solve()` |
| Được gọi trong runtime | ❌ Không | `evaluate_rag.py` gọi `RAGPipeline.answer()` trực tiếp, không qua `solver_first` |
| Thực sự hoạt động | ⚠️ Một phần | `try_solve()` chỉ xử lý đại số (phương trình, bất phương trình, Viète), **không giải được hình học** |
| Được kiểm thử | ✅ Có | `tests/test_solver_first.py` (16 test) |
| Giải bài toán thực tế (hình học) | ❌ Không | **0/100 câu hình học** được giải bởi `try_solve()` |

**Kết luận:** Geometry Solver **không có khả năng giải bài toán hình học**. Nó chỉ xử lý đại số cơ bản. Không được gọi trong pipeline đánh giá.

---

## 2. Geometry Verifier (`verifier.py` + `geometry_verify.py`)

| Tiêu chí | Trạng thái | Chi tiết |
|---|---|---|
| Tồn tại source code | ✅ Có | `verifier.py` (1700+ dòng), `geometry_verify.py` |
| Được gọi trong runtime | ✅ Có | `verify_answer()` được gọi trong `evaluate_rag.py` |
| Thực sự hoạt động | ⚠️ Một phần | Chỉ kiểm tra phương trình/bất phương trình/Viète. `_verify_geometry()` chỉ hỗ trợ 3 dạng: diện tích hình tròn, diện tích tam giác Heron, tổng góc đa giác |
| Được kiểm thử | ✅ Có | `tests/test_geometry_verify.py` (18 test), `tests/test_verifier.py` (26 test) |
| Kiểm tra định lý và từng bước | ❌ Không | Chỉ kiểm tra kết quả cuối, không kiểm tra từng bước suy luận |
| Hỗ trợ hình học tổng quát | ❌ Không | `geometry_verify.expected_value()` chỉ tính được **3/100** câu benchmark |

**Kết quả đo từ benchmark:**
- `geometry_verify.supports(question)` nhận diện **75/100** câu là hình học 2D.
- `geometry_verify.expected_value(question)` tính được chỉ **3/100** (triangle_area_heron, circle_area, polygon_angle_sum).
- Verification trên 100 câu: **3 verified, 0 failed, 97 unverified, 2 retry.**
- Verifier không bao giờ trả về `failed` (theo thiết kế, để tránh false negative), nên không có giá trị phát hiện lỗi.

**Kết luận:** Geometry Verifier **chỉ hỗ trợ 3 dạng hình học cơ bản**, không kiểm tra định lý hay từng bước suy luận. Hầu hết câu hình học đều `unverified`.

---

## 3. Geometry Parser

| Tiêu chí | Trạng thái | Chi tiết |
|---|---|---|
| Tồn tại module | ❌ Không có module riêng | Không có `geometry_parser.py` |
| Asy code → structured data | ❌ Không | `diagram_code` trong dataset chưa được parse thành dữ liệu có cấu trúc |
| Geometry graph | ❌ Không | Không có biểu diễn đồ thị hình học |
| SVG rendering | ⚠️ Có nhưng hạn chế | `geometry.py` có `render_geometry()` nhưng chỉ vẽ từ spec, không parse từ Asy |

**Kết luận:** **Chưa có Geometry Parser.** Asy code từ dataset không được sử dụng.

---

## 4. RAG Pipeline (`rag_pipeline.py` + `retrieval.py`)

| Tiêu chí | Trạng thái | Chi tiết |
|---|---|---|
| Tồn tại source code | ✅ Có | `rag_pipeline.py`, `retrieval.py` |
| Được gọi trong runtime | ✅ Có | Khi `--no-rag` không được chỉ định |
| Thực sự hoạt động | ✅ Có | `RAGPipeline.answer()` chạy, lấy context từ vector DB |
| Ít nhất 1 document liên quan | ❌ Không | Hit@1 = 2/100, Hit@5 = 3/100 |
| Cải thiện accuracy | ❌ Không | RAG ON (24%) < No-RAG (34%) |

**Kết luận:** RAG pipeline hoạt động kỹ thuật nhưng **retrieval kém** (hit@1 = 2%) và **làm giảm accuracy**. Không nên dùng cho Geometry trong trạng thái hiện tại.

---

## 5. LangGraph Orchestration

| Tiêu chí | Trạng thái | Chi tiết |
|---|---|---|
| Tồn tại | ⚠️ Có file nhưng không được dùng | `evaluate_rag.py` gọi `RAGPipeline.answer()` trực tiếp, không qua LangGraph |
| Yêu cầu LLM giải lại khi verifier lỗi | ❌ Không | Không có cơ chế retry/triết giải khi verification thất bại |

**Kết luận:** LangGraph không được sử dụng trong pipeline đánh giá hiện tại. Không có cơ chế auto-correct.

---

## 6. Diagram Processing

| Tiêu chí | Trạng thái | Chi tiết |
|---|---|---|
| Asy parser | ❌ Không | `diagram_code` không được parse |
| Diagram-to-structured-data | ❌ Không | Không có chuyển đổi từ hình sang dữ liệu cấu trúc |
| Vision model | ❌ Không | Không có module vision trong pipeline |
| SVG rendering | ⚠️ Có | `geometry.py` có `render_geometry()` nhưng không dùng cho benchmark |

**Kết luận:** **Không có khả năng xử lý hình** trong pipeline. Model chỉ nhận văn bản.

---

## 7. Local LLM Provider (`local_llm.py`)

| Tiêu chí | Trạng thái | Chi tiết |
|---|---|---|
| GGUF v5 | ✅ Có | `Qwen3-4B-math-v5-merged-Q4_K_M.gguf` (2.49 GB, Q4_K) |
| llama-server | ✅ Có | Cổng 8381, PID 1380, health OK |
| No cloud fallback | ✅ Có | Provider = local, không fallback |
| No cache | ✅ Có | `--no-cache` được sử dụng |

**Kết luận:** Model v5 chạy ổn định local. Không có vấn đề về provider.

---

## 8. Evaluator (`math_utils.py` + `answer_equivalence.py`)

| Tiêu chí | Trạng thái | Chi tiết |
|---|---|---|
| Bộ so sánh mới | ✅ Có | `answer_equivalence.py` với `compare_answers()` (PASS/FAIL/UNPARSEABLE) |
| Wrapper bool | ✅ Có | `math_utils.answers_equivalent()` delegate sang bộ mới |
| Đơn vị, độ, làm tròn | ✅ Có | Hỗ trợ đơn vị, độ, làm tròn đúng |
| Unit tests | ✅ Có | `tests/test_answer_equivalence.py` (35/35 PASS) |
| Evaluator bug xác định | ✅ Có | 1 case: `\mbox{}` vs `\text{}` (ID 3254) |

**Kết luận:** Evaluator mới hoạt động tốt, đã có unit test. Có 1 bug nhỏ về `\mbox{}` cần sửa.

---

## Tổng kết engine capability

| Module | Có file | Được gọi | Hoạt động thực tế | Giải hình học |
|---|---|---|---|---|
| Geometry Solver | ✅ | ❌ | ⚠️ (chỉ đại số) | ❌ (0/100) |
| Geometry Verifier | ✅ | ✅ | ⚠️ (3/100 dạng) | ❌ (chỉ 3 dạng cơ bản) |
| Geometry Parser | ❌ | ❌ | ❌ | ❌ |
| RAG Pipeline | ✅ | ✅ | ✅ (kỹ thuật) | ❌ (giảm accuracy) |
| LangGraph | ⚠️ | ❌ | ❌ | ❌ |
| Diagram Processing | ❌ | ❌ | ❌ | ❌ |
| Local LLM (v5) | ✅ | ✅ | ✅ | ⚠️ (34% accuracy) |
| Evaluator | ✅ | ✅ | ✅ | — |

**Điểm yếu chính:**
1. **Không có Geometry Solver** thực sự — `try_solve()` chỉ đại số.
2. **Không có Geometry Parser** — Asy code không được dùng.
3. **Không có vision/diagram processing** — model không đọc được hình.
4. **Verifier chỉ hỗ trợ 3 dạng** — hầu hết unverified.
5. **RAG làm giảm accuracy** — retrieval hit rate quá thấp.

**Module cần xây dựng trước:** Geometry Parser (Asy → structured data) và Geometry Solver (hình học).
