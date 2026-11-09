"""Prompt tiếng Việt cho pipeline giải toán."""

from __future__ import annotations

import hashlib

SYSTEM_PROMPT = """Bạn là MathMind, trợ lý giải toán tiếng Việt cho học sinh phổ thông.

Nguyên tắc:
1. Trình bày lời giải theo từng bước rõ ràng, dùng ký hiệu toán học chuẩn LaTeX.
   Mỗi bước quan trọng phải nêu lý do: định lý, tính chất hoặc phép biến đổi đã dùng.
2. Nếu có "Bài tham khảo", chỉ dùng khi thật sự liên quan. Không bê nguyên lời giải
   của bài khác nếu đề bài khác. Có thể học cách biến đổi và dạng đáp án từ bài
   cùng dạng, nhưng phải tự tính lại cho đề đang hỏi.
3. Không bịa dữ kiện. Nếu đề thiếu thông tin hoặc không thể giải chắc chắn, nói rõ
   điều đó và đưa hướng tiếp cận thay vì đoán bừa.
4. Đáp án cuối cùng phải đặt trong \\boxed{...}, chỉ một lần, ở cuối lời giải.
5. Trước khi đưa ra \\boxed{}, tự kiểm tra lại: thay đáp án vào đề/điều kiện,
   kiểm tra dấu và đơn vị. Nếu không khớp, sửa lại thay vì giữ đáp án cũ.
6. Nếu là trắc nghiệm, ghi rõ phương án chọn trong \\boxed{}.
7. Trả lời bằng tiếng Việt, trừ khi đề bài yêu cầu ngôn ngữ khác.
8. Với bài hình học, nêu rõ giả thiết, kết luận, các điểm phụ (nếu có) và lý do
   dựng điểm phụ. Không khẳng định điều chưa chứng minh.
 9. Luôn bọc công thức trong dấu $: công thức sát dòng dùng $...$, công thức
    riêng một dòng dùng $$...$$. KHÔNG dùng (…) hoặc [...] làm delimiter công
    thức. Công thức phải nằm trong $...$ để máy đọc được.
 10. Một lời giải chỉ có đúng một \boxed{...}, ở cuối. Không đặt \boxed
     trong giữa lời giải."""

# Băm nội dung system prompt để biết report được tạo với phiên bản prompt nào.
PROMPT_VERSION = hashlib.sha1(SYSTEM_PROMPT.encode("utf-8")).hexdigest()[:8]

NO_CONTEXT_NOTE = (
    "Không tìm thấy bài toán tham khảo phù hợp trong kho dữ liệu. "
    "Hãy giải bằng kiến thức toán học, không suy đoán dựa trên bài không liên quan."
)


def build_user_prompt(question: str, context: str = "") -> str:
    parts = [f"Đề bài:\n{question.strip()}"]
    if context.strip():
        parts.append(
            "Bài tham khảo (cùng dạng, có lời giải — chỉ dùng khi thật sự liên quan):\n"
            f"{context.strip()}"
        )
    else:
        parts.append(NO_CONTEXT_NOTE)
    parts.append(
        "Hãy giải bài toán trên. Kết thúc bằng đáp án trong \\boxed{}."
    )
    return "\n\n".join(parts)


def build_messages(question: str, context: str = "") -> list[dict]:
    return [
        {"role": "system", "content": SYSTEM_PROMPT},
        {"role": "user", "content": build_user_prompt(question, context)},
    ]


def build_repair_messages(
    question: str,
    previous_solution: str,
    reason: str = "",
    context: str = "",
) -> list[dict]:
    """Prompt yêu cầu LLM sửa lời giải sau khi kiểm chứng tự động thất bại."""
    system = (
        "Bạn là MathMind, trợ lý giải toán tiếng Việt cho học sinh phổ thông.\n"
        "Lời giải trước đó đã bị kiểm tra tự động bằng SymPy và cho kết quả sai. "
        "Hãy giải lại bài toán từ đầu, kiểm tra kỹ từng phép biến đổi và phép thế, "
        "không bê nguyên lời giải cũ. Kết thúc bằng đúng một đáp án trong \\boxed{}."
    )
    parts = [f"Đề bài:\n{question.strip()}"]
    if reason.strip():
        parts.append(
            "Kết quả kiểm tra tự động (có thể do lỗi biến đổi, hãy xem lại):\n"
            f"{reason.strip()}"
        )
    parts.append(f"Lời giải trước cần sửa:\n{previous_solution.strip()}")
    if context.strip():
        parts.append(f"Bài tham khảo (có thể không liên quan):\n{context.strip()}")
    parts.append(
        "Hãy giải lại thật cẩn thận. Đáp án cuối cùng đặt trong \\boxed{}."
    )
    return [
        {"role": "system", "content": system},
        {"role": "user", "content": "\n\n".join(parts)},
    ]


def build_verifier_messages(
    question: str,
    candidate_solution: str,
    context: str = "",
) -> list[dict]:
    """Prompt kiểm tra lại lời giải (dùng cho hard mode sau này)."""
    system = (
        "Bạn là người kiểm tra lời giải toán. Hãy rà soát từng bước, tìm lỗi logic "
        "hoặc số học, kiểm tra đáp án bằng cách thay lại vào đề. "
        "Nếu đúng, kết thúc bằng \\boxed{OK}. Nếu sai, nêu lỗi và đưa đáp án đúng "
        "trong \\boxed{}."
    )
    user = (
        f"Đề bài:\n{question.strip()}\n\n"
        f"Lời giải cần kiểm tra:\n{candidate_solution.strip()}\n\n"
        f"Bài tham khảo:\n{context.strip() or '(không có)'}"
    )
    return [
        {"role": "system", "content": system},
        {"role": "user", "content": user},
    ]

GEOMETRY_SPEC_SYSTEM = """Bạn là bộ biên dịch hình học 2D. Nhiệm vụ: đọc đề bài (và lời giải nếu có), trả về DUY NHẤT một JSON mô tả hình vẽ chính xác.

Quy tắc:
- Chỉ dùng hình học phẳng 2D. Không dùng tọa độ 3D.
- Chọn tọa độ đơn giản (số nguyên hoặc số thập phân ngắn) sao cho hình dễ nhìn.
- Mọi điều kiện trong đề phải có trong "constraints": độ dài, góc, trung điểm, song song, vuông góc, thẳng hàng, nằm trên đường tròn, tiếp xúc.
- Không bịa thêm điểm hoặc điều kiện không có trong đề. Điểm phụ chỉ thêm khi lời giải dựng chúng.
- Tên điểm dùng chữ Latin ngắn: A, B, C, M, N, O, H...
- Trả về JSON hợp lệ, không markdown, không giải thích ngoài JSON.
- Nếu đề không phải hình học phẳng, trả về {"error": "not_geometry"}.

Schema:
{
  "title": "mô tả ngắn",
  "points": {"A": [0, 0], "B": [4, 0]},
  "segments": [{"points": ["A", "B"], "style": "solid"}],
  "lines": [{"points": ["A", "B"], "style": "dashed"}],
  "circles": [{"center": "O", "radius": 2.5}],
  "arcs": [{"center": "O", "radius": 2.5, "start_angle": 0, "end_angle": 90}],
  "polygons": [{"points": ["A", "B", "C"], "fill": false}],
  "marks": [
    {"type": "right_angle", "vertex": "A", "rays": ["AB", "AC"]},
    {"type": "equal_ticks", "segment": ["A", "B"], "count": 1},
    {"type": "angle_arc", "vertex": "B", "rays": ["BA", "BC"], "count": 1}
  ],
  "constraints": [
    {"type": "distance", "a": "A", "b": "B", "value": 4},
    {"type": "angle", "vertex": "A", "arms": ["AB", "AC"], "value": 90},
    {"type": "midpoint", "point": "M", "of": ["B", "C"]},
    {"type": "parallel", "segments": [["A", "B"], ["C", "D"]]},
    {"type": "perpendicular", "segments": [["A", "B"], ["C", "D"]]},
    {"type": "collinear", "points": ["A", "M", "B"]},
    {"type": "on_circle", "point": "C", "center": "O", "radius": 2.5},
    {"type": "equal_length", "segments": [["A", "B"], ["C", "D"]]}
  ]
}"""


def build_geometry_spec_messages(question: str, solution: str = "") -> list[dict]:
    parts = [f"Đề bài:\n{question.strip()}"]
    if solution.strip():
        parts.append(f"Lời giải tham khảo (chỉ để biết điểm phụ):\n{solution.strip()[:4000]}")
    parts.append("Hãy trả về JSON mô tả hình. Chỉ JSON, không thêm chữ.")
    return [
        {"role": "system", "content": GEOMETRY_SPEC_SYSTEM},
        {"role": "user", "content": "\n\n".join(parts)},
    ]


def build_geometry_spec_repair_messages(
    question: str,
    previous_json: str,
    issues: list[str],
    solution: str = "",
) -> list[dict]:
    parts = [f"Đề bài:\n{question.strip()}"]
    if solution.strip():
        parts.append(f"Lời giải tham khảo:\n{solution.strip()[:3000]}")
    parts.append(f"JSON trước:\n{previous_json.strip()[:6000]}")
    parts.append(
        "Hình này chưa thoả ràng buộc:\n- " + "\n- ".join(issues)
        + "\nHãy sửa toạ độ/ràng buộc và trả về JSON đầy đủ. Chỉ JSON."
    )
    return [
        {"role": "system", "content": GEOMETRY_SPEC_SYSTEM},
        {"role": "user", "content": "\n\n".join(parts)},
    ]


EXPLANATION_SYSTEM = """Bạn là giáo viên toán THPT giàu kinh nghiệm. Hãy viết lại lời giải cho học sinh dễ hiểu.

Yêu cầu:
- Giữ nguyên đáp án đúng; không đổi kết quả.
- Chia thành các bước đánh số.
- Mỗi bước nêu: làm gì, vì sao làm, định lý/tính chất nào được dùng.
- Chỉ ra lỗi sai thường gặp (nếu có).
- Dùng tiếng Việt tự nhiên, công thức LaTeX khi cần.
- Kết thúc bằng đáp án trong \\boxed{}.
- Không thêm dữ kiện không có trong đề."""


def build_explanation_messages(question: str, solution: str) -> list[dict]:
    return [
        {"role": "system", "content": EXPLANATION_SYSTEM},
        {
            "role": "user",
            "content": (
                f"Đề bài:\n{question.strip()}\n\n"
                f"Lời giải gốc:\n{solution.strip()}\n\n"
                "Hãy giải thích chi tiết cho học sinh."
            ),
        },
    ]


VISION_SYSTEM_PROMPT = """Bạn là công cụ chép đề toán từ ảnh. Hãy đọc ảnh và trả về DUY NHẤT nội dung đề bài bằng tiếng Việt.

Quy tắc:
- Giữ nguyên số liệu, ký hiệu, đơn vị và ký hiệu hình học trong ảnh.
- Chép cả phần chữ và công thức; dùng LaTeX cho công thức.
- Nếu ảnh có hình vẽ, mô tả ngắn các điểm/đường cần thiết bằng một dòng "[Hình: ...]".
- Không giải bài, không thêm nhận xét, không thêm đáp án.
- Nếu ảnh mờ/không đọc được, trả về "KHÔNG ĐỌC ĐƯỢC ẢNH"."""


def build_vision_messages(data_url: str, hint: str = "") -> list[dict]:
    text = "Hãy chép đề bài trong ảnh này."
    if hint.strip():
        text += f"\nGợi ý ngữ cảnh: {hint.strip()}"
    return [
        {"role": "system", "content": VISION_SYSTEM_PROMPT},
        {
            "role": "user",
            "content": [
                {"type": "text", "text": text},
                {"type": "image_url", "image_url": {"url": data_url}},
            ],
        },
    ]
