# Limitations & Next Steps — Geometry Engine (TASK 02)

## 1. Hạn chế thực tế còn tồn tại

1. **Độ phủ bài toán đa bước phức tạp (Level 3–5)**: Bộ benchmark `rag_eval_geometry.csv` có nhiều bài toán olympiad/tổng hợp (tỉ lệ diện tích, biến đổi góc nhiều vòng, bất đẳng thức hình học, hình có yếu tố đại số ẩn) mà parser và solver tất định hiện tại trả về `UNSUPPORTED` (65/100 câu) hoặc `INSUFFICIENT_DATA` (23/100 câu).
2. **Dữ liệu `[asy]` trong benchmark**: 29 câu có mã `[asy]` nằm ở cột `problem_original` chứ không nằm ở `problem_vi` (câu hỏi đầu vào thực tế của `evaluate_rag.py`), nên khi chạy end-to-end chỉ nhận `problem_vi` thì chưa tận dụng được dữ kiện hình vẽ từ Asy. Ngoài ra, 12/29 khối `[asy]` dùng cú pháp/vòng lặp chưa hỗ trợ.
3. **Chưa có Computer Vision cho hình ảnh raster**: Hệ thống chưa có mô hình thị giác riêng để đọc tọa độ/quan hệ từ ảnh đề bài không có Asy.
4. **Suy luận đại số lồng trong hình học**: Các bài hình học đặt ẩn `x` rồi lập phương trình (ví dụ: tìm `x` để diện tích bằng ...) chưa được kết nối tự động từ `GeometryParser` sang `sympy.solve`.

## 2. Đề xuất TASK tiếp theo

- **TASK 03**: Mở rộng bộ giải phương trình hình học có ẩn (`x`) kết hợp `GeometryParser` + `sympy.solve`, và mở rộng rule suy luận nhiều bước cho tỉ số diện tích / tam giác đồng dạng / đường tròn nội-ngoại tiếp.
- **TASK 04**: Tích hợp nhận diện hình vẽ (VLM / Geometry Diagram Parser) cho các bài toán phụ thuộc hình vẽ.
