# Geometry Solver Report — MathMind-AI V2

## 1. Kiến trúc Modular (`ai_engine/geometry/solvers/`)

`GeometrySolver.solve(problem, max_steps=20, timeout_s=2.0) -> GeometrySolution` điều phối các solver chuyên biệt dùng SymPy tính toán chính xác (symbolic + rational):

1. **Triangle Solver (`triangle.py`)**:
   - Định lý Pythagoras (tính cạnh huyền và cạnh góc vuông), diện tích tam giác vuông.
   - Tổng ba góc tam giác (thường và tam giác vuông).
   - Tam giác đều (diện tích, chu vi, đường cao).
   - Diện tích đáy × chiều cao, công thức Heron (có kiểm tra bất đẳng thức tam giác), chu vi, đường trung tuyến.
   - Hai tam giác đồng dạng (tính cạnh theo tỉ số đồng dạng).
2. **Quadrilateral Solver (`quadrilateral.py`)**:
   - Hình vuông (S, C, đường chéo từ cạnh hoặc đường chéo).
   - Hình chữ nhật (S, C, đường chéo).
   - Hình bình hành (S, C), hình thoi (S, cạnh, C từ 2 đường chéo hoặc cạnh), hình thang (S từ 2 đáy và chiều cao).
3. **Circle Solver (`circle.py`)**:
   - Chu vi, diện tích từ bán kính/đường kính.
   - Góc ở tâm và góc nội tiếp cùng chắn cung.
   - Độ dài dây cung và khoảng cách từ tâm đến dây.
   - Độ dài tiếp tuyến từ điểm ngoài (`MT = sqrt(OM^2 - R^2)`).
   - Độ dài cung tròn và diện tích hình quạt.
4. **Polygon Solver (`polygon.py`)**:
   - Tổng góc trong `(n-2)*180°`, tổng góc ngoài `360°`.
   - Đa giác đều: mỗi góc trong, góc ngoài, chu vi, diện tích.
5. **Coordinate Geometry Solver (`coordinate.py`)**:
   - Khoảng cách 2 điểm, trung điểm, hệ số góc, phương trình đường thẳng qua 2 điểm.
   - Giao điểm 2 đường thẳng, kiểm tra song song / vuông góc.
   - Diện tích tam giác & đa giác bất kỳ bằng công thức Shoelace.
6. **Solid Geometry Solver (`solid.py`)**:
   - Hình lập phương, hình hộp chữ nhật, lăng trụ, hình chóp, hình trụ, hình nón, hình cầu (thể tích, diện tích xung quanh, diện tích toàn phần).
7. **Multi-step & Budget Control (`multistep.py`, `base.py`)**:
   - Phát hiện vòng lặp rule (`applied_rules`), giới hạn `max_steps=20` và `timeout_s=2.0s`.

## 2. Kết quả trên `data/evaluation/rag_eval_geometry.csv` (100 câu)

- `solved`: **11/100** câu (tất cả đều qua SymPy verification).
- `INSUFFICIENT_DATA`: **23/100** câu (đề thiếu dữ kiện số tường minh hoặc phụ thuộc hình vẽ phức tạp).
- `UNSUPPORTED`: **65/100** câu (các bài chứng minh/tổng hợp nhiều bước ngoài tập công thức hỗ trợ).
- `contradictory`: **1/100** câu.
