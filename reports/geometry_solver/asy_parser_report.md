# Asy Parser Report — MathMind-AI V2

## 1. Thiết kế an toàn (`ai_engine/geometry/asy_parser.py`)

- **Không thực thi mã**: Tuyệt đối không dùng `eval()` hay `exec()` trên mã Asymptote từ dataset.
- **Phân tích tĩnh các cú pháp hỗ trợ**:
  - `pair A = (x, y);` (tính biểu thức số học đơn giản an toàn qua SymPy `parse_expr` với whitelist hàm toán học).
  - `pair M = midpoint(A--B);` -> quan hệ `midpoint`.
  - `pair P = foot(A, B, C);` -> quan hệ `altitude_foot` + `right_angle`.
  - `pair H = intersectionpoint(A--P, B--Q);` -> quan hệ `intersection`.
  - `draw(A--B--C--cycle);`, `draw(A--P^^B--Q);` -> các đối tượng `point` và `segment`.
  - `draw(Circle(O, r));` -> đối tượng `circle`.
  - `draw(rightanglemark(A, B, C, ...));` -> quan hệ `right_angle`.
  - `label("$A$", A, ...);` -> nhận diện điểm.
- Mọi câu lệnh ngoài danh sách trên được ghi vào `unsupported_statements` (không suy đoán hình học).

## 2. Kết quả trên 29 câu có `[asy]` trong `rag_eval_geometry.csv`

- Tổng số câu có `[asy]` (trong `problem_original`): **29**
- `parsed` (trích xuất được đối tượng/quan hệ): **17/29**
- `UNSUPPORTED`: **12/29**

## 3. Hạn chế

- Trong `rag_eval_geometry.csv`, mã `[asy]` nằm ở cột `problem_original` (và `solution_vi`), không nằm trong `problem_vi` dùng làm input mặc định của `evaluate_rag.py`.
- Không hỗ trợ các macro Asymptote tùy biến, vòng lặp `for`, hàm người dùng tự định nghĩa hoặc xử lý ảnh raster (cần mô hình Vision riêng nếu muốn đọc ảnh đề bài).
