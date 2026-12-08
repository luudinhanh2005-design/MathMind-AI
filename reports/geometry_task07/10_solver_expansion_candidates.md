# 10 — Solver Expansion Candidates (TASK 07.2)

Mục tiêu: đề xuất **tối đa 2** hướng mở rộng subtype cho Geometry Solver dựa trên taxonomy thực tế của TASK 06. TASK 07.2 **không triển khai** các mở rộng này; đây là đầu vào cho TASK 07.3.

## 1. Tiêu chí chọn

1. Số câu hiện **FAIL** nhiều, không phải câu đã PASS (tránh regression).
2. **Text-only**: `has_diagram == False`, mọi dữ kiện nằm trong đề bài.
3. Target relation rõ ràng, `solver_eligible == True`.
4. Có công thức/hệ thức đóng, kiểm chứng được bằng verifier hiện tại.
5. Không trùng với subtype đã có; không cần Cloud LLM/RAG/model mới.
6. Chi phí triển khai và bề mặt rủi ro thấp.

## 2. Tổng hợp ứng viên

| Ứng viên | Số câu | PASS hiện tại | FAIL hiện tại | Diagram | Target | Độ phức tạp | Gain tối đa (100 câu) |
|---|---:|---:|---:|---:|---|---|---:|
| A — Triangle cevian metrics | 4 | 0 | 4 | 0 | length, radius, area | Trung bình | +4 |
| B — Polygon composite metrics | 3 | 0 | 3 | 0 | area, perimeter, length | Trung bình–cao | +3 |

Cả 7 câu đều đang FAIL, không có câu nào đang PASS → nếu solver mới đúng và gate chặt, rủi ro regression trực tiếp bằng 0. Tuy nhiên vẫn phải kiểm tra regression trên 62 câu UNSUPPORTED còn lại và toàn bộ 100 câu.

## 3. Ứng viên A — Triangle cevian metrics

### Câu mục tiêu

| ID | Level | Target | Reference | Nội dung rút gọn | Kiến thức cần |
|---|---|---|---|---|---|
| 3035 | 3 | length | `17/2` | Tam giác vuông cạnh 8, 15; tìm trung tuyến đến cạnh huyền. | Trong tam giác vuông, trung tuyến ứng với cạnh huyền bằng nửa cạnh huyền. |
| 3188 | 4 | length | `4` | Tam giác vuông `AB=6`, `BC=3√3`; trung tuyến `AM`, `CN` cắt nhau tại `P`; tìm `CP`. | Trung tuyến, trọng tâm chia 2:1, định lý Pythagoras. |
| 3218 | 4 | radius | `√15` | Tam giác có ba cạnh 12, 14, 16; tìm bán kính đường tròn nội tiếp. | Heron + `r = S/p` (nửa chu vi). |
| 3362 | 5 | area | `108/25` | Tam giác cân `AB=BC=5`, `AC=6`; chân đường cao `E`, `D`; tính diện tích `DEC`. | Đường cao, tam giác đồng dạng, tỉ số diện tích. |

### Vì sao chọn

- 4/4 đang FAIL, đều không có diagram, target rõ (`solver_eligible=True`).
- Cùng một “họ” hình học: tam giác được xác định bằng cạnh/góc, sau đó tính các đại lượng dẫn xuất (trung tuyến, trọng tâm, đường cao, inradius). Có thể dùng chung bước dựng tam giác và kiểm tra hợp lệ.
- Công thức đóng, kết quả hữu tỉ/căn thức, phù hợp evaluator hiện tại.
- 3188 và 3218 là dạng kinh điển, dễ viết unit test; 3035 rất đơn giản; 3362 khó hơn nhưng vẫn giải được bằng toạ độ/đồng dạng.

### Phạm vi triển khai đề xuất (TASK 07.3)

- Thêm subtype nội bộ, ví dụ `triangle_cevian_metric`, với các operation:
  - `median_length` (tam giác thường và tam giác vuông),
  - `centroid_division` / giao trung tuyến,
  - `inradius_from_sides` (Heron),
  - `altitude_foot_area` (tam giác cân, đường cao từ hai đỉnh).
- Không thay đổi prompt, không thêm RAG, không đổi target extractor.
- Verifier: yêu cầu `VERIFIED` trước khi promote; lưu `subtype`, `formula_id`, `inputs`, `target` trong trace.
- Nếu không dựng được tam giác (dữ kiện mâu thuẫn/thiếu), trả `INSUFFICIENT_DATA` hoặc `UNSUPPORTED`, tuyệt đối không đoán.

### Tiêu chí chấp nhận

- 4/4 câu trên được solver xử lý và `VERIFIED`, evaluator trả `PASS` (hoặc giải thích rõ nếu reference/evaluator khác).
- Không thay đổi verdict của 96 câu còn lại trong paired run.
- Unit test cho từng công thức, gồm tam giác vuông, tam giác thường, tam giác cân, và trường hợp không hợp lệ.
- Không tăng `solver_promoted` ngoài các câu đã `VERIFIED`.

## 4. Ứng viên B — Polygon composite metrics

### Câu mục tiêu

| ID | Level | Target | Reference | Nội dung rút gọn | Kiến thức cần |
|---|---|---|---|---|---|
| 3158 | 3 | area | `300` | Đa giác hình mũi tên `ABCDEFG`, các góc vuông tại `A,C,D,E,F`; `BC=FG=5`, `CD=FE=20`, `DE=10`, `AB=AG`; tính diện tích. | Phân rã đa giác trực giao thành hình chữ nhật/tam giác; ràng buộc `AB=AG`. |
| 3375 | 5 | perimeter | `20+√2` | Bát giác đều góc với `AB=1, BC=2, CD=3, DE=4, EF=FG=2`; tính chu vi. | Điều kiện vector khép kín của đa giác đều góc; tính cạnh còn lại. |
| 3082 | 5 | length | `2000√2−2000` | Cắt tam giác vuông cân ở mỗi góc hình vuông cạnh 2000 để được bát giác đều; tìm cạnh. | Quan hệ hình học giữa cạnh bát giác và phần cắt. |

### Vì sao chọn

- 3/3 FAIL, 0 diagram, 0 PASS → gain thuần nếu làm đúng.
- 3158 và 3375 nằm trong **20-câu subset** đang dùng cho repeat test, nên có thể đánh giá nhanh trên subset trước khi chạy full 100.
- Là “họ” bài toán đa giác với dữ kiện cạnh/góc cho trước, không cần hiểu hình ảnh.

### Rủi ro / độ phức tạp

- 3158 yêu cầu dựng đa giác trực giao từ các cạnh và ràng buộc `AB=AG`; nếu chỉ dùng công thức diện tích đơn giản sẽ sai. Cần biểu diễn toạ độ/đoạn thẳng.
- 3375 cần điều kiện khép kín của đa giác đều góc (tổng vector cạnh = 0), có thể giải bằng đại số; đây là dạng khó nhất trong 3 câu.
- 3082 là công thức hình học đơn giản hơn, nhưng “bát giác đều” ở đây là đều cạnh (regular octagon) — cần phân biệt với “đều góc”.
- Vì độ phức tạp cao hơn A, chỉ nên làm sau khi A ổn định.

### Tiêu chí chấp nhận

- 3/3 câu được xử lý, `VERIFIED`, `PASS`.
- Không thay đổi verdict 97 câu còn lại.
- Unit test cho: đa giác trực giao, đa giác đều góc, cắt góc hình vuông; kiểm tra trường hợp dữ kiện không khép kín → `INSUFFICIENT_DATA`/`UNSUPPORTED`.
- Chạy lại 20-subset: 3158 và 3375 phải chuyển từ FAIL sang PASS, các câu khác không đổi.

## 5. Các nhóm không chọn (và lý do)

| Nhóm | Số câu | Lý do không chọn |
|---|---:|---|
| Circle shaded/composite | 14 (9 diagram) | Phụ thuộc hình vẽ, nhiều cấu hình tiếp xúc; solver text-only không đủ dữ kiện. |
| Quadrilateral shaded/folding | 8 (6 diagram) | Cần hiểu vùng tô bóng/gấp hình; rủi ro cao. |
| Solid composite/3D | 16 (2 diagram) | Đa dạng (trụ, nón cụt, cầu ngoại tiếp), 9 câu đã PASS → gain thấp, regression risk. |
| Coordinate | 3 | Quá ít, không đồng nhất. |
| Target extraction fail | 17 | Không phải lỗi thiếu subtype; phải sửa extractor, ngoài phạm vi solver expansion. ID 3366 thuộc nhóm này nên bị loại khỏi ứng viên A dù hình thức giống. |

## 6. Khuyến nghị cho TASK 07.3

1. Triển khai **A trước** (4 câu, công thức rõ, text-only, 0 regression trực tiếp).
2. Sau khi A đạt acceptance criteria, triển khai **B** (3 câu; đo nhanh trên 20-subset vì có 3158/3375).
3. Mỗi thay đổi phải có feature flag riêng, unit test, và paired benchmark trên cùng 20-subset + full 100.
4. Không thay đổi prompt, evaluator, reference, dataset, model, hay target extractor trong cùng thay đổi.
5. Báo cáo rõ: `attempted`, `verified`, `promoted`, `regressions`; không dùng “solved” nếu verifier không `VERIFIED`.
