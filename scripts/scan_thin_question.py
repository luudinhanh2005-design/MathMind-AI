"""Đo quét ngưỡng is_thin_question trên các câu hỏi hợp lệ (phi thử nghiệm)."""

from __future__ import annotations

from ai_engine.steps.builder import build_solution
from verifier import _leftover_words, is_thin_question

CASES = (
    ("Gieo một con xúc xắc rồi tung đồng xu. Có bao nhiêu kết quả có thể?", True),
    ("Lấy ngẫu nhiên 3 bi từ hộp 5 bi đỏ và 3 bi xanh. Có bao nhiêu kết quả khác nhau?", True),
    ("Tính diện tích của tam giác có ba cạnh 3, 4, 5 cm.", True),
    ("Tính diện tích của hình vuông ABCD có cạnh 4 cm.", True),
    ("Cho a = 5, b = 3. Tính giá trị của biểu thức 2a - 3b.", True),
    ("Giải phương trình |x - 3| = 4.", True),
    ("Tính đạo hàm của hàm số y = x^3 + 2x.", True),
    ("Một hộp có 5 bi đỏ và 3 bi xanh. Lấy ngẫu nhiên 1 bi. Tính xác suất lấy được bi đỏ.", True),
    ("Khảo sát hàm số y = x^2 - 4x + 3.", True),
    ("Giải phương trình 2x² − 5x + 2 = 0.", True),
    ("Cho tam giác ABC vuông tại A có AB = 6 cm, AC = 8 cm. Tính diện tích.", False),
    ("Diện tích của hình vuông ABCD là 100 cm² và AE = 2 cm. Diện tích của hình vuông EFGH là bao nhiêu?", False),
    ("Mỗi bước của mô hình này yêu cầu thời gian chuẩn bị và tải dữ liệu ngoài; tôi muốn đóng NLP reimplement một lớp cụ thể. Tìm C(5, 2)?", False),
    ("Tại sao ngày 24/11 nhiều bạn không đi học?", False),
)


def main() -> None:
    for question, expected in CASES:
        thin = is_thin_question(question)
        leftover = len(_leftover_words(question))
        status = "OK" if thin == expected else "INCONSISTENT"
        print(f"{status:14} thin={thin} leftover={leftover} || {question[:64]}")


if __name__ == "__main__":
    main()
