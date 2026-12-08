# Geometry Parser Report — MathMind-AI V2

## 1. Phạm vi hỗ trợ (`ai_engine/geometry/parser.py`)

`GeometryParser.parse(problem, asy_code=None) -> GeometryProblem` phân tích đề toán hình học tiếng Việt thành cấu trúc `objects`, `givens`, `relations`, `targets`, `diagram`, `status`, `issues`.

### Đối tượng nhận diện
- Điểm (kèm tọa độ `A(x, y)` / `A = (x, y)`), đoạn thẳng (`AB`), đường thẳng (`d: y = mx + b`), góc (`góc A`, `góc BAC`, `\angle ABC`).
- Tam giác (`tam giác ABC`, `vuông tại A`, `vuông cân tại A`, `cân tại A`, `đều`).
- Tứ giác: hình vuông, hình chữ nhật, hình bình hành, hình thoi, hình thang, tứ giác.
- Đường tròn / hình tròn (`(O, R)`), bán kính, đường kính, dây cung, tiếp tuyến, góc ở tâm, góc nội tiếp.
- Đa giác (`ngũ giác`, `lục giác`, ..., `đa giác đều n cạnh`).
- Hình không gian: lập phương, hộp chữ nhật, lăng trụ, chóp, trụ, nón, cầu.

### Quan hệ nhận diện
- `right_angle` (`vuông tại A`, `góc BAC = 90 độ`, `rightanglemark` từ Asy), `perpendicular` (`vuông góc`, `\perp`), `parallel` (`song song`, `//`), `midpoint` (`trung điểm`), `similar` (`đồng dạng`, `\sim`), `isosceles`, `equilateral`, `tangent`, `chord`, `altitude`, `median`, `angle_bisector`, `perpendicular_bisector`, `symmetric`, `collinear`, `intersect`, `on_circle`, `on_line`.

## 2. Kết quả kiểm thử trên `data/evaluation/rag_eval_geometry.csv` (100 câu)

- `parsed`: **90/100** câu
- `UNSUPPORTED`: **9/100** câu
- `INSUFFICIENT_DATA`: **1/100** câu

## 3. Giới hạn

- Các bài toán word problem nhiều mệnh đề phức tạp hoặc chỉ mô tả hình vẽ qua hình ảnh raster (không có số liệu tường minh trong text/Asy) chưa trích xuất đủ toàn bộ quan hệ ẩn.
- Không tự suy đoán hoặc tự tạo dữ kiện không có trong đề; khi thiếu dữ kiện trả về `INSUFFICIENT_DATA`, khi mâu thuẫn trả về `CONTRADICTORY`.
