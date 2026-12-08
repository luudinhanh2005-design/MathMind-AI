"""Cổng kiểm tra phạm vi câu hỏi của AI Tutor.

Module thuần Python, **không gọi LLM**. Mục tiêu:

- Chỉ cho câu hỏi toán học có đủ nội dung đi vào pipeline giải.
- Câu ngoài phạm vi toán bị từ chối ngay, không gọi local/cloud.
- Câu chỉ là yêu cầu suông ("giải giúp tôi", "kiểm tra lời giải của tôi")
  được hỏi lại đề/lời giải thay vì để model tự bịa đề.

Nguyên tắc an toàn: không chắc chắn thì hỏi lại, tuyệt đối không đoán đề.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Any

MATH = "math"
NON_MATH = "non_math"
NEEDS_CLARIFICATION = "needs_clarification"

# ---------------------------------------------------------------------------
# Thông điệp cố định (không phụ thuộc LLM, không thay đổi theo model)
# ---------------------------------------------------------------------------

MESSAGE_NON_MATH = (
    "Mình chỉ hỗ trợ các câu hỏi toán học (số học, đại số, hình học, lượng giác, "
    "xác suất, giải tích...). Câu hỏi này nằm ngoài phạm vi nên mình chưa thể giải. "
    "Bạn hãy gửi một bài toán cụ thể nhé."
)

MESSAGE_NEEDS_CLARIFICATION = (
    "Mình chưa thấy đề bài cụ thể. Bạn hãy dán đề toán (hoặc đề kèm lời giải nếu "
    "muốn mình kiểm tra) để mình hỗ trợ chính xác, tránh đoán đề."
)

MESSAGE_GREETING = (
    "Xin chào! Mình là MathMind, trợ lý giải toán. Bạn hãy gửi một bài toán cụ thể "
    "để mình bắt đầu nhé."
)


@dataclass(frozen=True)
class ScopeDecision:
    """Kết quả phân loại phạm vi câu hỏi."""

    intent: str
    category: str
    reason: str
    message: str = ""

    @property
    def is_math(self) -> bool:
        return self.intent == MATH

    def to_dict(self) -> dict[str, str]:
        return {
            "intent": self.intent,
            "category": self.category,
            "reason": self.reason,
        }


# ---------------------------------------------------------------------------
# Tín hiệu toán học
# ---------------------------------------------------------------------------

# LaTeX / ký hiệu toán rõ ràng.
_LATEX_RE = re.compile(
    r"\\(?:frac|sqrt|boxed|begin|end|cdot|times|div|pm|mp|le|ge|neq|approx|"
    r"sum|prod|int|lim|log|ln|sin|cos|tan|cot|pi|theta|alpha|beta|gamma|Delta|"
    r"angle|vec|overline|in|notin|subset|cup|cap|infty)(?![a-zA-Z])",
    re.IGNORECASE,
)

# Cặp $...$ / $$...$$ là dấu hiệu công thức toán (kể cả khi nội dung là chữ).
_DOLLAR_MATH_RE = re.compile(r"\$[^$\n]{1,300}\$")

_MATH_SYMBOL_RE = re.compile(
    r"[√π∞≤≥≠≈±×÷∑∏∫∂∇∠°²³⁴ⁿ∆ΔΣΩθαβγλμσφω∈∉⊂⊃∪∩∅→⇒⇔]"
)

# 2 + 3, 8*5, 10:2, 2 cộng 3...
_ARITH_RE = re.compile(
    r"\d+(?:[.,]\d+)?\s*(?:[+\-*/×÷^:]|cộng|trừ|nhân|chia)\s*\d",
    re.IGNORECASE,
)

# x = 1, 2x = 4, AB = 3...
_EQUATION_RE = re.compile(r"(?:\d|[a-zA-Z])\s*=\s*(?:\d|[a-zA-Z]|\\|\()")

# x + 1, 2x - 3, y^2...
_VAR_OP_RE = re.compile(r"\b[a-zA-Z]\s*(?:[+\-*/^]|\\cdot|\\times)\s*[a-zA-Z0-9]")

_POWER_RE = re.compile(r"[a-zA-Z0-9)]\s*\^\s*[a-zA-Z0-9(]")

_FRACTION_RE = re.compile(r"\d+\s*/\s*\d+")

_FACTOR_OF_RE = re.compile(r"\bfactors?\s+of\s+\d", re.IGNORECASE)

_PERCENT_RE = re.compile(r"\d+(?:[.,]\d+)?\s*%")

_UNIT_RE = re.compile(
    r"\d+(?:[.,]\d+)?\s*(?:cm|mm|km|dm|m|kg|g|mg|l|ml|m2|m3|cm2|cm3|"
    r"giờ|phút|giây|ngày|tuần|tháng|năm|tuổi|độ\s*[CF]|đồng|nghìn|triệu|tỉ|"
    r"feet|foot|inch(?:es)?|miles?|yards?|pounds?|ounces?|gallons?|quarts?|"
    r"cups?|teaspoons?|tablespoons?|dollars?|cents?|years?|days?|hours?|"
    r"minutes?|seconds?|degrees?|units?)\b",
    re.IGNORECASE,
)

# Câu hỏi toán tiếng Anh dạng có lời (kể cả khi không có ký hiệu LaTeX).
_EN_MATH_QUESTION_RE = re.compile(
    r"\b(?:"
    r"how\s+many|how\s+much|"
    r"what\s+is\s+the\s+(?:value|sum|number|total|difference|product|"
    r"average|mean|median|remainder|ratio|length|width|height|area|volume|"
    r"perimeter|probability|distance|midpoint|slope|maximum|minimum)|"
    r"find\s+the|determine\s+the|calculate|compute|simplify|evaluate|"
    r"express\s+your\s+answer|round\s+to|nearest|in\s+terms\s+of|"
    r"what\s+fraction|what\s+percent|what\s+is\s+the\s+probability|"
    r"what\s+is\s+the\s+(?:largest|smallest|least|greatest)"
    r")\b",
    re.IGNORECASE,
)

# "hai cộng ba" (tránh nhầm "ba nhân vật").
_NUM_WORD = (
    r"(?:một|hai|ba|bốn|năm|sáu|bảy|tám|chín|mười|mười một|mười hai|"
    r"trăm|nghìn|triệu|tỉ)"
)
_WORD_ARITH_RE = re.compile(
    rf"\b{_NUM_WORD}\s+(?:cộng|trừ|nhân|chia)\s+{_NUM_WORD}\b",
    re.IGNORECASE,
)

# Số viết bằng chữ tiếng Anh (dùng cho câu hỏi dạng lời, không có chữ số).
_EN_NUMBER_WORD_RE = re.compile(
    r"\b(?:one|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve|"
    r"thirteen|fourteen|fifteen|sixteen|seventeen|eighteen|nineteen|twenty|"
    r"thirty|forty|fifty|sixty|seventy|eighty|ninety|hundred|thousand|"
    r"million|billion|half|halves|third|thirds|fourth|fourths|fifth|fifths|"
    r"twice|thrice|dozen)\b",
    re.IGNORECASE,
)

# Số đếm tiếng Việt. Chỉ dùng kèm tín hiệu toán, không dùng một mình
# (vì "một", "ba", "năm" còn xuất hiện trong câu ngoài toán).
_VI_NUMBER_WORD_RE = re.compile(
    r"\b(?:một|hai|ba|bốn|năm|sáu|bảy|tám|chín|mười|mười\s+một|mười\s+hai|"
    r"mười\s+ba|mười\s+bốn|mười\s+lăm|mười\s+sáu|mười\s+bảy|mười\s+tám|mười\s+chín|"
    r"hai\s+mươi|ba\s+mươi|bốn\s+mươi|năm\s+mươi|sáu\s+mươi|bảy\s+mươi|"
    r"tám\s+mươi|chín\s+mươi|một\s+trăm|hai\s+trăm|ba\s+trăm|bốn\s+trăm|"
    r"năm\s+trăm|sáu\s+trăm|bảy\s+trăm|tám\s+trăm|chín\s+trăm|nghìn|triệu|tỉ|tá|nửa)\b",
    re.IGNORECASE,
)

# Danh từ/toán ngữ tiếng Việt đủ đặc thù để tự nó đã là toán.
_VI_STRONG_MATH_NOUN_RE = re.compile(
    r"\b(?:"
    r"xác\s+suất|phương\s+trình|bất\s+phương\s+trình|hệ\s+phương\s+trình|"
    r"đạo\s+hàm|tích\s+phân|nguyên\s+hàm|giới\s+hạn|logarit|lôgarit|"
    r"tam\s+giác|tứ\s+giác|lục\s+giác|ngũ\s+giác|bát\s+giác|đa\s+giác|"
    r"hình\s+tròn|đường\s+tròn|hình\s+vuông|hình\s+chữ\s+nhật|hình\s+thang|"
    r"hình\s+bình\s+hành|hình\s+thoi|hình\s+lập\s+phương|hình\s+hộp|"
    r"hình\s+nón|hình\s+trụ|hình\s+cầu|lăng\s+trụ|hình\s+chóp|"
    r"số\s+nguyên\s+tố|hợp\s+số|ước\s+số|ước\s+dương|ước\s+nguyên|"
    r"bội\s+(?:của|số|nguyên)|số\s+dư|phần\s+dư|chữ\s+số|số\s+chính\s+phương|"
    r"cấp\s+số\s+cộng|cấp\s+số\s+nhân|dãy\s+số|số\s+hạng|term\s+thứ|"
    r"số\s+cách|cách\s+sắp\s+xếp|tổ\s+hợp|chỉnh\s+hợp|hoán\s+vị|giai\s+thừa|"
    r"nghiệm\s+(?:của|kép|phương\s+trình)|vô\s+nghiệm|biệt\s+thức|hệ\s+số|"
    r"đa\s+thức|phân\s+số|hỗn\s+số|số\s+nguyên|số\s+tự\s+nhiên|số\s+thực|"
    r"số\s+phức|số\s+chẵn|số\s+lẻ|số\s+dương|số\s+âm|"
    r"hàm\s+số|đồ\s+thị|parabol|tiệm\s+cận|cực\s+trị|"
    r"tọa\s+độ|vectơ|vector|ma\s+trận|định\s+thức|"
    r"diện\s+tích|chu\s+vi|thể\s+tích|bán\s+kính|đường\s+kính|"
    r"số\s+đo\s+góc|trung\s+điểm|giao\s+điểm|đường\s+thẳng|đoạn\s+thẳng|"
    r"đường\s+chéo|vận\s+tốc|quãng\s+đường|trung\s+bình|trung\s+vị|"
    r"phương\s+sai|độ\s+lệch\s+chuẩn|tổng\s+của|hiệu\s+của|tích\s+của|"
    r"thương\s+của|yếu\s+tố\s+(?:dương\s+)?của"
    r")\b",
    re.IGNORECASE,
)

# Danh từ định lượng thường gặp trong bài toán có lời văn. Cần thêm tín hiệu
# "có số liệu" + "có câu hỏi" để tránh nhầm câu đời thường.
_VI_WORD_PROBLEM_NOUN_RE = re.compile(
    r"\b(?:cách|cạnh|mặt|đỉnh|ngày|giờ|phút|giây|tuần|tháng|năm|quả|chiếc|"
    r"cuốn|trận|đội|nhóm|ghế|bàn|hộp|viên|bi|bậc|điểm|lần|phần|"
    r"tỉ\s+lệ|phần\s+trăm|chữ\s+số|chữ\s+cái|số\s+lượng|"
    r"trọng\s+lượng|khối\s+lượng|vận\s+tốc|quãng\s+đường|thời\s+gian|"
    r"diện\s+tích|chu\s+vi|thể\s+tích|khoảng\s+cách|độ\s+dài|chiều\s+dài|"
    r"chiều\s+rộng|chiều\s+cao)\b",
    re.IGNORECASE,
)

# Động từ/cụm hỏi toán tiếng Việt.
_VI_MATH_ASK_RE = re.compile(
    r"\b(?:bao\s+nhiêu|bao\s+lâu|tính|tìm|xác\s+định|cho\s+biết|hỏi|"
    r"chứng\s+minh|rút\s+gọn|so\s+sánh|sắp\s+xếp|đếm|làm\s+tròn|ước\s+lượng|"
    r"tối\s+thiểu|tối\s+đa|nhỏ\s+nhất|lớn\s+nhất|ít\s+nhất|nhiều\s+nhất|"
    r"trung\s+bình|tổng\s+(?:của|các|hai|ba)|hiệu\s+(?:của|hai|ba)|"
    r"tích\s+(?:của|hai|ba)|thương\s+(?:của|hai|ba)|"
    r"chia\s+hết|chia\s+cho|chia\s+đều|phép\s+(?:cộng|trừ|nhân|chia)|"
    r"là\s+bao\s+nhiêu|bằng\s+bao\s+nhiêu)\b",
    re.IGNORECASE,
)

_VI_GAP_TIMES_RE = re.compile(
    r"\bgấp\s+(?:đôi|ba|bốn|năm|sáu|bảy|tám|chín|mười|\d+)\s+lần\b",
    re.IGNORECASE,
)

_VI_ANGLE_RE = re.compile(
    r"\bgóc\s+(?:\d|bằng|vuông|nhọn|tù|bẹt)\b"
    r"|\b(?:quay|xuay)\s+\d+\s*độ\b"
    r"|\bhướng\s+(?:bắc|nam|đông|tây)\b"
    r"|\b(?:chiều|ngược\s+chiều)\s+kim\s+đồng\s+hồ\b",
    re.IGNORECASE,
)

# sin(x), log(2), lim...
_FUNCTION_RE = re.compile(r"\b(?:sin|cos|tan|cot|log|ln|lim)\s*[\(\[0-9a-zA-Z]", re.IGNORECASE)


# Từ khoá toán học đặc thù (không dùng động từ chung như "tính", "tìm").
_MATH_KEYWORDS_RE = re.compile(
    r"\b(?:"
    r"toán\s+học|đại\s+số|hình\s+học|giải\s+tích|lượng\s+giác|xác\s+suất|"
    r"thống\s+kê|tổ\s+hợp|chỉnh\s+hợp|hoán\s+vị|số\s+học|số\s+nguyên|"
    r"số\s+thực|số\s+phức|phân\s+số|hỗn\s+số|thập\s+phân|phần\s+trăm|"
    r"tỉ\s+lệ|tỷ\s+lệ|vectơ|vector|tọa\s+độ|ma\s+trận|định\s+thức|"
    r"logarit|lũy\s+thừa|căn\s+bậc|căn\s+thức|giai\s+thừa|đa\s+thức|"
    r"phương\s+trình|bất\s+phương\s+trình|hệ\s+phương\s+trình|"
    r"hằng\s+đẳng\s+thức|đạo\s+hàm|tích\s+phân|nguyên\s+hàm|giới\s+hạn|"
    r"vi\s+phân|chuỗi|hàm\s+số|đồ\s+thị|parabol|tiệm\s+cận|cực\s+trị|"
    r"tam\s+giác|tứ\s+giác|hình\s+tròn|đường\s+tròn|hình\s+vuông|"
    r"hình\s+chữ\s+nhật|hình\s+thang|hình\s+bình\s+hành|hình\s+thoi|"
    r"hình\s+lập\s+phương|hình\s+hộp|hình\s+nón|hình\s+trụ|hình\s+cầu|"
    r"đa\s+giác|chu\s+vi|diện\s+tích|thể\s+tích|đường\s+cao|"
    r"đường\s+trung\s+tuyến|đường\s+phân\s+giác|tiếp\s+tuyến|đồng\s+dạng|"
    r"vuông\s+góc|song\s+song|bán\s+kính|đường\s+kính|cung\s+tròn|dây\s+cung|"
    r"nguyên\s+tố|hợp\s+số|ước\s+chung|bội\s+chung|ucln|bcnn|chia\s+hết|"
    r"đồng\s+dư|thừa\s+số|định\s+lý|định\s+nghĩa|công\s+thức|tính\s+chất|"
    r"quy\s+tắc|pythagoras|pitago|chứng\s+minh|rút\s+gọn|"
    r"equation|derivative|integral|probability|triangle|circle|rectangle|"
    r"square|area|volume|perimeter|algebra|geometry|calculus|matrix|vector|"
    r"polynomial|fraction|percentage|ratio|logarithm|solve|calculate|compute|"
    r"simplify|prove|evaluate|graph|angle|radius|diameter|"
    r"sequence|arithmetic|geometric|integer|digit|divisible|multiple|"
    r"remainder|quotient|numerator|denominator|exponent|coefficient|"
    r"inequality|midpoint|slope|intercept|vertex|polygon|hexagon|pentagon|"
    r"octagon|prism|pyramid|cylinder|cone|sphere|circumference|chord|tangent|"
    r"permutation|factorial|median|proportion|decimal|vertices|"
    r"arithmetic\s+sequence|geometric\s+sequence|common\s+multiple|"
    r"common\s+factor|prime\s+number|prime\s+numbers|prime\s+factor|"
    r"composite\s+number|number\s+of\s+ways|arrange\s+the\s+letters|"
    r"hexagonal\s+prism|term\s+of\s+the|nth\s+term|100th\s+term|"
    r"coordinate\s+system|coordinate\s+plane|positive\s+difference|"
    r"common\s+difference|number\s+of\s+edges|number\s+of\s+faces|"
    r"number\s+of\s+vertices"
    r")\b",
    re.IGNORECASE,
)

# ---------------------------------------------------------------------------
# Tín hiệu ngoài phạm vi toán
# ---------------------------------------------------------------------------

# Các yêu cầu sáng tác/dịch rõ ràng: thắng cả tín hiệu số (ví dụ "bài thơ về 2+2").
_HARD_NON_MATH_RE = re.compile(
    r"\b(?:viết|sáng\s+tác|compose)\s+(?:một\s+)?(?:bài\s+thơ|đoạn\s+văn|bài\s+văn|bài\s+hát)\b"
    r"|\bdịch\s+(?:sang|đoạn|câu|bài)\b"
    r"|\btranslate\b",
    re.IGNORECASE,
)

_NON_MATH_RE = re.compile(
    r"\b(?:"
    r"bài\s+thơ|đoạn\s+thơ|bài\s+văn|đoạn\s+văn|ngữ\s+văn|văn\s+học|"
    r"tác\s+phẩm|nhân\s+vật|truyện|tiểu\s+thuyết|thơ|"
    r"lịch\s+sử|triều\s+đại|chiến\s+tranh|tổng\s+thống|chính\s+trị|"
    r"bầu\s+cử|cách\s+mạng|vua|"
    r"địa\s+lý|địa\s+lí|thủ\s+đô|quốc\s+gia|châu\s+lục|khí\s+hậu|"
    r"thời\s+tiết|núi|sông|biển|đại\s+dương|du\s+lịch|"
    r"tiếng\s+anh|ngữ\s+pháp|từ\s+vựng|phiên\s+âm|phát\s+âm|"
    r"translate|translation|grammar|vocabulary|"
    r"nấu\s+ăn|công\s+thức\s+nấu|món\s+ăn|thực\s+đơn|phở|bánh\s+mì|"
    r"ăn\s+gì|uống\s+gì|"
    r"bóng\s+đá|cầu\s+thủ|đội\s+tuyển|phim|ca\s+sĩ|bài\s+hát|âm\s+nhạc|"
    r"game|trò\s+chơi|giải\s+trí|"
    r"lập\s+trình|code|python|javascript|html|css|sql|phần\s+mềm|"
    r"sức\s+khỏe|bệnh|thuốc|triệu\s+chứng|bác\s+sĩ|"
    r"hành\s+tinh|mặt\s+trời|vũ\s+trụ|thiên\s+văn|ngôi\s+sao|"
    r"tính\s+cách|tình\s+yêu|bạn\s+gái|bạn\s+trai|gia\s+đình|"
    r"thời\s+trang|mua\s+gì|giá\s+vàng|chứng\s+khoán|bitcoin|"
    r"kể\s+chuyện|chuyện\s+cười|"
    r"who\s+is|what\s+is\s+the\s+capital|history|geography|weather|"
    r"movie|football"
    r")\b",
    re.IGNORECASE,
)

# ---------------------------------------------------------------------------
# Chào hỏi / cảm ơn
# ---------------------------------------------------------------------------

_GREETING_RE = re.compile(
    r"^\s*(?:xin\s+chào|chào(?:\s+(?:bạn|em|anh|chị|mọi\s+người))?|"
    r"hello|hi|hey|alo|hí)(?:[!.,\s]*(?:bạn|em|anh|chị|mọi\s+người|nhé|nha))*\s*[!.,\s]*$",
    re.IGNORECASE,
)

_THANKS_RE = re.compile(
    r"^\s*(?:cảm\s+ơn|thank(?:\s+you)?|thanks|tạm\s+biệt|bye)"
    r"(?:[!.,\s]*(?:bạn|em|anh|chị|nhé|nha))*\s*[!.,\s]*$",
    re.IGNORECASE,
)

# ---------------------------------------------------------------------------
# Yêu cầu suông (không có đề cụ thể)
# ---------------------------------------------------------------------------

_REQUEST_RE = re.compile(
    r"\b(?:"
    r"giải(?:\s+(?:giúp|hộ|dùm|đi|với|bài))?|"
    r"làm(?:\s+(?:giúp|hộ|dùm))?|"
    r"kiểm\s+tra|check|"
    r"xem(?:\s+(?:giúp|hộ))?|"
    r"hướng\s+dẫn|gợi\s+ý|hint|"
    r"giúp(?:\s+(?:tôi|mình|em|bạn))?|help|"
    r"tạo(?:\s+(?:giúp|hộ))?|"
    r"cho\s+(?:tôi|mình|em)|"
    r"đáp\s+án|kết\s+quả|lời\s+giải|bài\s+giải|"
    r"solve|explain|answer|solution"
    r")\b",
    re.IGNORECASE,
)

# Từ chung, không mang nội dung đề bài. Dùng để phát hiện câu yêu cầu suông.
_GENERIC_WORDS = {
    "bài", "câu", "đề", "phép", "toán", "học", "đại", "số", "hình", "giải",
    "tích", "lượng", "giác", "xác", "suất", "thống", "kê", "tổ", "hợp",
    "chỉnh", "hoán", "vị", "phương", "trình", "hệ", "bất", "lời", "đáp",
    "án", "kết", "quả", "tập", "của", "tôi", "mình", "em", "bạn", "này",
    "đó", "kia", "trên", "dưới", "giúp", "hộ", "dùm", "với", "ạ", "nhé",
    "nha", "đi", "cho", "thì", "sao", "làm", "thích", "kiểm", "tra", "xem",
    "hướng", "dẫn", "gợi", "ý", "nên", "thế", "nào", "ra", "bao", "nhiêu",
    "bậc", "nhất", "hai", "ba", "bốn", "năm", "sáu", "bảy", "tám", "chín",
    "mười", "vô", "tỉ", "chứa", "căn", "logarit", "mũ", "tính", "cần",
    "muốn", "hỏi", "thêm", "chi", "tiết", "cụ", "thể", "dạng", "ví", "dụ",
    "minh", "họa", "một", "vài", "các", "những", "tạo", "tương", "tự",
    "định", "lý", "nghĩa", "công", "thức", "chất", "quy", "tắc", "hãy",
    "vui", "lòng", "dùm", "nhờ", "bạn", "ơi", "như", "thế", "nào", "đâu",
    "gì", "sao", "bao", "nhiêu", "đúng", "không", "chưa", "rồi", "hộ",
}


def _normalize(question: str) -> str:
    return re.sub(r"\s+", " ", str(question or "")).strip()


def _has_math_expression(text: str) -> bool:
    has_number = bool(re.search(r"\d", text) or _EN_NUMBER_WORD_RE.search(text))
    return bool(
        _LATEX_RE.search(text)
        or _DOLLAR_MATH_RE.search(text)
        or _MATH_SYMBOL_RE.search(text)
        or _ARITH_RE.search(text)
        or _EQUATION_RE.search(text)
        or _VAR_OP_RE.search(text)
        or _POWER_RE.search(text)
        or _FRACTION_RE.search(text)
        or _FACTOR_OF_RE.search(text)
        or _PERCENT_RE.search(text)
        or _UNIT_RE.search(text)
        or _WORD_ARITH_RE.search(text)
        or _FUNCTION_RE.search(text)
        or (has_number and _EN_MATH_QUESTION_RE.search(text))
    )


def _is_generic_request(text: str) -> bool:
    """True nếu câu chỉ là yêu cầu suông, không có đề/công thức cụ thể."""
    if not _REQUEST_RE.search(text):
        return False
    remainder = _REQUEST_RE.sub(" ", text)
    if re.search(r"\d", remainder) or _MATH_SYMBOL_RE.search(remainder):
        return False
    tokens = [token.lower() for token in re.findall(r"\w+", remainder, flags=re.UNICODE)]
    meaningful = [token for token in tokens if token not in _GENERIC_WORDS]
    return not meaningful


def _has_quantitative_cue(text: str) -> bool:
    """Có số liệu/đơn vị cụ thể (chữ số, số bằng chữ Việt, % hoặc đơn vị)."""
    return bool(
        re.search(r"\d", text)
        or _VI_NUMBER_WORD_RE.search(text)
        or _PERCENT_RE.search(text)
        or _UNIT_RE.search(text)
    )


def _looks_like_concrete_math(text: str) -> bool:
    """Câu có đủ dấu hiệu của một bài toán cụ thể (dù diễn đạt đời thường).

    Chỉ dùng để *cho qua*, không dùng để chặn: câu có số liệu + câu hỏi +
    danh từ định lượng, hoặc có toán ngữ đặc thù. Nhờ vậy các bài toán chứa
    từ đời thường ("quốc gia", "trò chơi", "sách lịch sử") không bị chặn nhầm.
    """
    if _VI_STRONG_MATH_NOUN_RE.search(text) or _VI_ANGLE_RE.search(text):
        return True
    # Câu hỏi tiếng Anh có số liệu + cấu trúc hỏi toán (how many, find the…).
    if re.search(r"\d", text) and _EN_MATH_QUESTION_RE.search(text):
        return True
    if not _has_quantitative_cue(text):
        return False
    if not (_VI_MATH_ASK_RE.search(text) or _VI_GAP_TIMES_RE.search(text)):
        return False
    return bool(_VI_WORD_PROBLEM_NOUN_RE.search(text))


def classify_scope(question: str, mode: str = "solve") -> ScopeDecision:
    """Phân loại câu hỏi thành ``math`` / ``non_math`` / ``needs_clarification``.

    ``mode`` hiện chỉ mang tính tương thích; guard hoạt động giống nhau cho mọi
    chế độ để tránh lọt câu ngoài phạm vi.

    Thứ tự ưu tiên được thiết kế để **không chặn nhầm bài toán tiếng Việt**:
    sáng tác/dịch → chào hỏi → yêu cầu suông → bài toán cụ thể → biểu thức toán
    → chủ đề ngoài toán → từ khoá toán → hỏi lại.
    """
    del mode  # giữ tham số cho API ổn định
    text = _normalize(question)
    if not text:
        return ScopeDecision(
            intent=NEEDS_CLARIFICATION,
            category="empty",
            reason="Câu hỏi rỗng",
            message=MESSAGE_NEEDS_CLARIFICATION,
        )

    # 1. Sáng tác/dịch rõ ràng: ngoài toán, kể cả khi có số.
    if _HARD_NON_MATH_RE.search(text):
        return ScopeDecision(
            intent=NON_MATH,
            category="creative_or_translation",
            reason="Yêu cầu sáng tác/dịch, không phải bài toán",
            message=MESSAGE_NON_MATH,
        )

    # 2. Chào hỏi / cảm ơn ngắn.
    if _GREETING_RE.match(text):
        return ScopeDecision(
            intent=NON_MATH,
            category="greeting",
            reason="Lời chào",
            message=MESSAGE_GREETING,
        )
    if _THANKS_RE.match(text):
        return ScopeDecision(
            intent=NON_MATH,
            category="greeting",
            reason="Lời cảm ơn/tạm biệt",
            message=MESSAGE_GREETING,
        )

    # 3. Yêu cầu suông: hỏi lại thay vì đoán đề.
    if _is_generic_request(text):
        return ScopeDecision(
            intent=NEEDS_CLARIFICATION,
            category="request_only",
            reason="Chỉ có yêu cầu, chưa có đề/lời giải cụ thể",
            message=MESSAGE_NEEDS_CLARIFICATION,
        )

    # 4. Bài toán cụ thể (kể cả khi câu chứa từ đời thường).
    if _looks_like_concrete_math(text):
        return ScopeDecision(
            intent=MATH,
            category="concrete_problem",
            reason="Có số liệu và câu hỏi/danh từ toán học cụ thể",
        )

    # 5. Chủ đề ngoài toán rõ ràng.
    if _NON_MATH_RE.search(text):
        return ScopeDecision(
            intent=NON_MATH,
            category="other_subject",
            reason="Chủ đề không thuộc toán học",
            message=MESSAGE_NON_MATH,
        )

    # 6. Biểu thức/ký hiệu toán rõ ràng: cho qua.
    if _has_math_expression(text):
        return ScopeDecision(
            intent=MATH,
            category="expression",
            reason="Có công thức/ký hiệu/số liệu toán học",
        )

    # 7. Từ khoá toán học đặc thù (kể cả câu hỏi lý thuyết).
    if _MATH_KEYWORDS_RE.search(text):
        return ScopeDecision(
            intent=MATH,
            category="keyword",
            reason="Có từ khoá toán học",
        )

    # 8. Không đủ tín hiệu: hỏi lại, không đoán.
    return ScopeDecision(
        intent=NEEDS_CLARIFICATION,
        category="ambiguous",
        reason="Không đủ tín hiệu để xác định là bài toán",
        message=MESSAGE_NEEDS_CLARIFICATION,
    )


def build_blocked_payload(
    question: str,
    decision: ScopeDecision,
    *,
    latency: float = 0.0,
) -> dict[str, Any]:
    """Payload tương thích ``SolveResponse`` cho câu bị chặn/hỏi lại.

    Không chứa ``verification`` (để UI không hiện badge "Chưa kiểm chứng") và
    đánh dấu rõ ``scope`` để frontend ẩn nút vẽ hình.
    """
    status = "out_of_scope" if decision.intent == NON_MATH else "needs_clarification"
    return {
        "question": question,
        "answer": decision.message,
        "final_answer": "",
        "sources": [],
        "provider": "scope_guard",
        "model": "scope_guard",
        "cached": False,
        "used_rag": False,
        "truncated": False,
        "verification": None,
        "figure": None,
        "explanation": "",
        "difficulty": "easy",
        "latency": latency,
        "top_k": 0,
        "reasoning_effort": "",
        "usage": {},
        "attempts": [],
        "timings": {},
        "evaluation": {
            "status": status,
            "score": 0.0,
            "reasons": [decision.reason],
            "checks": [],
            "needs_cloud": False,
            "needs_retry": False,
            "mode": "solve",
        },
        "orchestration": {
            "framework": "scope_guard",
            "ai_mode": "",
            "nodes_executed": ["scope_guard"],
            "local_attempts": 0,
            "retry_count": 0,
            "retrieval": {"used": False},
            "tool": None,
            "fallback": None,
        },
        "model_source": "Scope guard (local)",
        "inference_device": "",
        "hardware": {},
        "fallback_used": False,
        "fallback_reason": "",
        "cloud_confirmation_required": False,
        "execution_status": status,
        "error": "",
        "question_type": decision.intent,
        "scope": decision.to_dict(),
    }


__all__ = [
    "MATH",
    "NON_MATH",
    "NEEDS_CLARIFICATION",
    "MESSAGE_NON_MATH",
    "MESSAGE_NEEDS_CLARIFICATION",
    "MESSAGE_GREETING",
    "ScopeDecision",
    "classify_scope",
    "build_blocked_payload",
]
