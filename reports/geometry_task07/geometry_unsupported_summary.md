# 09 — UNSUPPORTED Taxonomy (TASK 07.2)

## 1. Nguồn dữ liệu và phương pháp

- Trace nguồn: `data/evaluation/runs/task06_trace_norag_nocache_20261208/predictions.csv` (100 câu).
- Mỗi dòng có cột `geometry_trace` (JSON). Toàn bộ số liệu dưới đây được **đếm trực tiếp từ trace**, không lấy từ báo cáo TASK 06.
- Taxonomy chỉ phân loại các câu có `solver_status == "UNSUPPORTED"`.
- Đầu ra máy đọc: `reports/geometry_task07/08_unsupported_taxonomy.csv` (69 dòng, `question_id` duy nhất).
- Nhãn `primary_category` / `secondary_category` được gán thủ công bằng cách đọc nội dung câu hỏi; `failure_type` lấy trực tiếp từ `fallback_reason` của trace. Đây là điểm cần nêu rõ vì nhãn chủ đề không phải là output của solver.

## 2. Đối chiếu số liệu TASK 06 (xác minh lại)

| Chỉ số | TASK 06 báo cáo | Đếm lại từ trace | Kết luận |
|---|---:|---:|---|
| UNSUPPORTED | 69/73 | 69 | khớp |
| `geometry_detected` | 73 | 73 | khớp |
| `solver_executed` | 73 | 73 | khớp |
| `solver_eligible == True` | 56/73 | 56 | khớp |
| `solver_promoted == True` | 2/100 | 2 | khớp |

Phân bố `solver_status` đầy đủ (100 câu):

| Status | Số câu |
|---|---:|
| UNSUPPORTED | 69 |
| NOT_RUN | 27 |
| solved | 2 |
| INSUFFICIENT_DATA | 1 |
| contradictory | 1 |

- 27 câu `NOT_RUN` đều có `geometry_detected == False` (không phát hiện cấu trúc hình học đủ điều kiện), không phải lỗi runtime.
- 2 câu `solved` + `VERIFIED`: ID 3162 và 3234.
- 1 câu `INSUFFICIENT_DATA`: ID 3013 (eligible nhưng thiếu dữ kiện).
- 1 câu `contradictory`: ID 3336 (`verifier_status == FAILED`).
- 56 eligible = 52 UNSUPPORTED + 2 solved + 1 insufficient + 1 contradictory. Vì vậy con số 56/73 là nhất quán.

`fallback_reason` của 73 câu được gọi solver:

| fallback_reason | Số câu |
|---|---:|
| `solver_unsupported` | 52 |
| `target_not_ok` | 17 |
| `solver_insufficient_data` | 1 |
| `solver_contradictory` | 1 |
| rỗng (đã solved) | 2 |

## 3. Phân bố taxonomy (69 câu UNSUPPORTED)

### 3.1 Theo nhóm hình học chính

| Primary category | Số câu | PASS | FAIL | UNPARSEABLE | Có diagram |
|---|---:|---:|---:|---:|---:|
| Triangle | 25 | 7 | 17 | 1 | 5 |
| Solid | 16 | 9 | 6 | 1 | 2 |
| Circle | 14 | 3 | 11 | 0 | 9 |
| Quadrilateral | 8 | 1 | 7 | 0 | 6 |
| Polygon | 3 | 0 | 3 | 0 | 0 |
| Coordinate | 3 | 1 | 1 | 1 | 0 |
| **Tổng** | **69** | **21** | **45** | **3** | **22** |

### 3.2 Theo loại thất bại

| failure_type | Số câu | Ý nghĩa |
|---|---:|---|
| `unsupported_subtype` | 52 | Target extractor nhận đúng đại lượng, solver đủ điều kiện nhưng chưa có subtype/công thức tương ứng. |
| `target_extraction` | 17 | Không xác định được đại lượng cần tìm (`target_relation` rỗng, confidence 0.2, `solver_eligible=False`). |

17 ID thuộc `target_extraction`:
`2998, 3005, 3019, 3021, 3046, 3130, 3148, 3153, 3243, 3275, 3277, 3278, 3313, 3366, 3367, 3418, 3425`.

Đây **không phải** ứng viên mở rộng solver subtype; muốn cải thiện phải sửa target extractor (ngoài phạm vi TASK 07.2 và không được tự ý thay đổi trong task này).

### 3.3 Theo target relation

| Target | Số câu |
|---|---:|
| area | 26 |
| (rỗng — target extraction fail) | 17 |
| length | 11 |
| volume | 5 |
| perimeter | 3 |
| radius | 2 |
| angle | 2 |
| height | 1 |
| coordinate | 1 |
| diameter | 1 |

### 3.4 Theo level

| Level | Số câu |
|---|---:|
| Level 5 | 18 |
| Level 4 | 16 |
| Level 3 | 13 |
| Level 1 | 13 |
| Level 2 | 9 |

### 3.5 Diagram dependence

- 22/69 câu (31.9%) có `has_diagram=True`: Circle 9, Quadrilateral 6, Triangle 5, Solid 2.
- 47/69 câu không có diagram. Đây là nhóm phù hợp nhất để mở rộng solver bằng text-only vì không phụ thuộc hiểu hình vẽ.

## 4. Các dạng thất bại chính

1. **Target extraction fail (17 câu).** Câu hỏi yêu cầu đại lượng không được biểu diễn rõ bằng một `target_relation` hiện có (ví dụ hỏi tỉ lệ phần trăm, số hình, góc ngoài, `n` trong `nπ`, hoặc câu hỏi có nhiều đại lượng). Extractor gán confidence 0.2 và trả target rỗng. Ví dụ: 2998, 3148, 3243, 3366.
2. **Unsupported subtype — đại số tam giác (Triangle).** 25 câu, trong đó 17 FAIL. Nhiều câu chỉ cần hệ thức trung tuyến/đường cao/phân giác/bán kính nội tiếp, không có hình vẽ. Đây là nhóm có mật độ cơ hội cao nhất.
3. **Unsupported subtype — hình khối (Solid).** 16 câu, 9 đã PASS nhờ LLM. Chỉ 6 FAIL, trong đó 2 câu có diagram. Cơ hội tăng điểm thấp hơn và rủi ro regression cao hơn vì đa số đang PASS.
4. **Circle / Quadrilateral phụ thuộc hình vẽ.** 9/14 Circle và 6/8 Quadrilateral có diagram; phần lớn là diện tích vùng tô bóng, tiếp xúc, cấu hình nhiều đường tròn. Không phù hợp để mở rộng solver text-only trong ngắn hạn.
5. **Polygon dạng ghép / đều góc (3 câu, 0 PASS).** Toàn bộ FAIL, không diagram, nhưng cần dựng hình hoặc ràng buộc vector. Là ứng viên tiềm năng thứ hai.
6. **Coordinate (3 câu).** Quá ít và không đồng nhất (trung điểm, số hình chữ nhật, đường kính) để tạo subtype riêng.

## 5. Diễn giải và giới hạn

- **Upper bound lý thuyết:** nếu solver mới xử lý hoàn hảo toàn bộ 69 câu UNSUPPORTED, tối đa chỉ cải thiện được 48 câu (45 FAIL + 3 UNPARSEABLE), vì 21 câu đã PASS bằng LLM. Con số 69 không phải là "69 câu sẽ được cứu".
- **Rủi ro regression:** 21 câu đang PASS nằm trong nhóm UNSUPPORTED; bất kỳ promotion nào cho các câu này đều có thể làm giảm accuracy nếu solver sai. Solver phải có gate và verifier chặt.
- **Chất lượng nhãn:** `primary_category` do một người gán, chưa có kiểm định độc lập; một số câu nằm giữa hai nhóm (ví dụ tam giác trong hình khối, đường tròn trong tứ giác). Vì vậy chỉ nên dùng để xếp hạng ứng viên, không dùng làm ground truth tuyệt đối.
- **Phạm vi:** taxonomy dựa trên một run TASK 06 (100 câu, solver ON, no-RAG, no-cache). Không suy rộng cho toàn bộ dataset lớn hơn.
- **Không thay đổi evaluator/solver:** TASK 07.2 chỉ đọc trace và phân loại; không sửa `answer_equivalence.py`, `geometry_solver.py`, `geometry_verifier.py` hay target extractor.

## 6. Kết luận cho TASK 07.3

- Ưu tiên mở rộng các subtype **text-only, target rõ, hiện đang FAIL**: nhóm tam giác (trung tuyến/đường cao/phân giác/nội tiếp) và nhóm polygon ghép.
- Không mở rộng cho Circle/Quadrilateral phụ thuộc diagram trong ngắn hạn.
- 17 câu target extraction không giải quyết bằng solver subtype; cần task riêng cho extractor.
- Chi tiết ứng viên và tiêu chí chọn nằm trong `10_solver_expansion_candidates.md`.
