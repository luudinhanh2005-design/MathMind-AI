# Geometry Verifier Report — MathMind-AI V2

## 1. Phương pháp kiểm chứng (`ai_engine/geometry/verifier.py`)

`GeometryVerifier.verify(problem, solution, llm_answer=None, llm_final_answer=None) -> GeometryVerificationResult` thực hiện 5 lớp kiểm tra:

1. **Kiểm tra dữ kiện đầu vào**: Phát hiện mâu thuẫn (`CONTRADICTORY` -> `FAILED`) hoặc thiếu dữ kiện (`INSUFFICIENT_DATA`).
2. **Kiểm tra hỗ trợ dạng toán**: Phân biệt rõ `UNSUPPORTED` (khi chưa có đáp án LLM) và `UNVERIFIED` (khi LLM có đáp án nhưng Solver chưa hỗ trợ dạng toán).
3. **Kiểm tra phép tính bằng SymPy**: Đánh giá lại từng biểu thức trong `solution.calculations` qua `sympy.simplify(a - b) == 0` để phát hiện sai phép cộng/nhân/căn/bình phương.
4. **Kiểm tra tính nhất quán hình học**: Kiểm tra tính dương của độ dài/diện tích/thể tích, miền hợp lệ của góc, bất đẳng thức tam giác, quan hệ `d = 2R`.
5. **Independent Verification (Đối chiếu Solver vs Qwen3-4B)**: So sánh `solution.exact_expr` với `llm_final_answer` bằng `answer_equivalence.are_equivalent` + kiểm tra xung đột đơn vị (`cm` vs `m`, ...). Nếu khác nhau -> trả `FAILED` và ghi rõ mâu thuẫn.

## 2. Năm trạng thái chuẩn

- `VERIFIED`: Có đủ cơ sở và đã kiểm chứng bằng SymPy + nhất quán hình học.
- `FAILED`: Phát hiện mâu thuẫn dữ kiện, phép tính sai, sai đơn vị, hoặc xung đột giữa Solver và LLM.
- `UNVERIFIED`: Chưa đủ cơ sở kết luận (không bao giờ đánh dấu `VERIFIED` chỉ vì LLM tự tin).
- `INSUFFICIENT_DATA`: Đề bài thiếu dữ kiện.
- `UNSUPPORTED`: Dạng toán chưa được hỗ trợ.
