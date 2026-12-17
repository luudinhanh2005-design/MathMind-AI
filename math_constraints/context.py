"""Phân tích ngữ cảnh đề bài tiếng Việt cho hệ thống ràng buộc.

Mục tiêu là phân loại *loại đại lượng* đang được hỏi và nhận diện các câu
hỏi dạng "tìm tham số / biện luận" để **bỏ qua** kiểm tra giá trị đơn lẻ,
tránh chấm oan.
"""

from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass, field
from enum import Enum

from .units import UnitMention, extract_units, mixed_units


class QuantityType(str, Enum):
    POSITIVE_LENGTH = "POSITIVE_LENGTH"
    POSITIVE_INT = "POSITIVE_INT"
    NON_NEGATIVE_INT = "NON_NEGATIVE_INT"
    DIGIT = "DIGIT"
    LEADING_DIGIT = "LEADING_DIGIT"
    INTEGER = "INTEGER"
    PROBABILITY = "PROBABILITY"
    PERCENTAGE = "PERCENTAGE"
    TRIG_RATIO = "TRIG_RATIO"
    TRIANGLE_ANGLE = "TRIANGLE_ANGLE"
    REAL_NUMBER = "REAL_NUMBER"
    UNKNOWN = "UNKNOWN"


class TargetType(str, Enum):
    """Loại mục tiêu mà đề bài đang hỏi."""

    SOLVE_VAR = "solve_var"
    EVALUATE_EXPR = "evaluate_expr"
    EXTREMUM = "extremum"
    COUNT_SOLUTIONS = "count_solutions"
    PROVE = "prove"
    CLASSIFY = "classify"
    UNKNOWN = "unknown"


@dataclass(frozen=True)
class Bound:
    """Một ràng buộc khoảng đơn giản cho biến, ví dụ ``x > 2``."""

    var: str
    low: float | None = None
    low_inclusive: bool = True
    high: float | None = None
    high_inclusive: bool = True

    def contains(self, value: float, tol: float = 1e-9) -> bool:
        if self.low is not None:
            if value < self.low - tol:
                return False
            if not self.low_inclusive and abs(value - self.low) <= tol:
                return False
        if self.high is not None:
            if value > self.high + tol:
                return False
            if not self.high_inclusive and abs(value - self.high) <= tol:
                return False
        return True


@dataclass
class QuestionContext:
    question: str
    normalized: str
    quantity: QuantityType = QuantityType.UNKNOWN
    skip_value_check: bool = False
    asks_parameter: bool = False
    parameter_var: str = ""
    condition_type: str = ""
    distinct: bool = False
    mentions_complex: bool = False
    bounds: list[Bound] = field(default_factory=list)
    water_speed: float | None = None
    asks_boat_speed: bool = False
    target_type: TargetType = TargetType.UNKNOWN
    target_expr: str = ""
    var_domain_hint: list[str] = field(default_factory=list)
    angle_unit: str = ""
    units: list[UnitMention] = field(default_factory=list)
    mixed_units: bool = False


def normalize_text(text: str) -> str:
    """Chữ thường, bỏ dấu tiếng Việt và ký hiệu LaTeX để so khớp từ khoá."""

    value = (text or "").lower().replace("đ", "d")
    value = unicodedata.normalize("NFD", value)
    value = "".join(char for char in value if unicodedata.category(char) != "Mn")
    value = value.replace("\\", " ")
    value = re.sub(r"\s+", " ", value)
    return value.strip()


_PARAMETER_PATTERNS = (
    r"\btim\s+m\b",
    r"\btim\s+tham\s+so\b",
    r"\btham\s+so\s+m\b",
    r"\bdieu\s+kien\s+cua\b",
    r"\btap\s+nghiem\b",
    r"\bbien\s+luan\b",
    r"\bvoi\s+gia\s+tri\s+nao\s+cua\b",
    r"\btim\s+tat\s+ca\s+cac\s+gia\s+tri\b",
    r"\bgia\s+tri\s+cua\s+m\b",
    r"\bkhoang\b(?!\s*cach)",
    r"\bdoan\b(?!\s*thang)",
)

_PARAMETER_VAR_RE = re.compile(
    r"\btim\s+([a-z])\b"
    r"|(?:tim|voi)\s+(?:cac\s+)?gia\s+tri\s+(?:cua\s+)?([a-z])\b"
    r"|tim\s+tham\s+so\s+([a-z])\b"
    r"|bai\s+toan\s+chua\s+tham\s+so\s+([a-z])\b"
)

_CONDITION_PATTERNS = (
    (r"nghiem\s+kep", "double_root"),
    (r"vo\s+nghiem", "no_real"),
    (r"co\s+nghiem\b(?!.*phan biet)", "has_root"),
    (r"co\s+2\s+nghiem\s+phan\s+biet", "two_distinct_roots"),
    (r"2\s+nghiem\s+phan\s+biet", "two_distinct_roots"),
    (r"co\s+2\s+nghiem\b(?!.*phan biet)", "two_roots"),
    (r"2\s+nghiem\b(?!.*phan biet)", "two_roots"),
    (r"2\s+nghiem\s+trai\s+dau", "opposite_signs"),
    (r"trai\s+dau", "opposite_signs"),
    (r"2\s+nghiem\s+duong\s+phan\s+biet", "both_positive_distinct"),
    (r"2\s+nghiem\s+duong\b(?!.*phan biet)", "both_positive"),
    (r"2\s+nghiem\s+am\s+phan\s+biet", "both_negative_distinct"),
    (r"2\s+nghiem\s+am\b(?!.*phan biet)", "both_negative"),
)

_REAL_NUMBER_KEYWORDS = (
    "toa do",
    "hoanh do",
    "tung do",
    "cao do",
    "do dai dai so",
    "vecto",
    "vector",
    "so phuc",
    "truc so",
)

_POSITIVE_INT_KEYWORDS = (
    "so nguoi",
    "so hoc sinh",
    "so cong nhan",
    "so san pham",
    "so xe",
    "so chuyen",
    "so canh",
    "so dinh",
    "so mat",
    "nguyen duong",
    "so nguyen duong",
)

_NON_NEGATIVE_INT_KEYWORDS = (
    "so tu nhien",
    "so cach",
    "so nghiem",
    "so phan tu",
    "so tap",
    "chi so",
    "so hang",
    "so mu",
    "chu so",
    "bao nhieu cach",
    "bao nhieu so",
    "bao nhieu nghiem",
    "bao nhieu phan tu",
)

_POSITIVE_LENGTH_KEYWORDS = (
    "do dai",
    "chieu dai",
    "chieu rong",
    "chieu cao",
    "canh",
    "ban kinh",
    "duong kinh",
    "chu vi",
    "dien tich",
    "the tich",
    "quang duong",
    "van toc",
    "thoi gian",
    "khoi luong",
    "nong do",
    "mat do",
    "luu luong",
    "cong suat",
    "dien tro",
)

_COMPLEX_KEYWORDS = ("so phuc", "tren c", "mathbb{c}", "tap so phuc")


def _contains_any(text: str, keywords: tuple[str, ...]) -> bool:
    return any(keyword in text for keyword in keywords)


def _detect_quantity(text: str) -> QuantityType:
    # Ưu tiên các trường hợp đặc biệt/ghi đè trước.
    if _contains_any(text, _REAL_NUMBER_KEYWORDS):
        return QuantityType.REAL_NUMBER

    if "xac suat" in text:
        return QuantityType.PROBABILITY
    if "phan tram" in text or "ti le phan tram" in text:
        return QuantityType.PERCENTAGE

    # Giá trị sin/cos (không phải bài hỏi góc).
    if (
        ("tinh sin" in text or "tinh cos" in text or "gia tri cua sin" in text
         or "gia tri cua cos" in text
         or ("sin" in text and "tinh" in text)
         or ("cos" in text and "tinh" in text))
        and not any(p in text for p in ("goc giua", "phuong trinh", "pt ", "= sin", "= cos"))
    ):
        return QuantityType.TRIG_RATIO

    # Góc của tam giác / số đo góc (loại trừ góc giữa đường/vectơ/mặt phẳng).
    if "goc" in text and not any(
        phrase in text
        for phrase in (
            "goc giua",
            "goc tao boi",
            "goc hop boi",
            "goc cua hai duong",
            "duong thang",
            "vecto",
            "vector",
            "mat phang",
        )
    ):
        if (
            "tam giac" in text
            or "so do goc" in text
            or "tinh goc" in text
            or re.search(r"\bgoc\s+[abc]\b", text)
        ):
            return QuantityType.TRIANGLE_ANGLE

    # Chữ số: chỉ khi hỏi một chữ số cụ thể (không phải "bao nhiêu chữ số"/"tổng").
    if "chu so" in text and not any(
        keyword in text for keyword in ("bao nhieu", "tong")
    ):
        if any(
            keyword in text
            for keyword in ("dau tien", "dau cua", "hang dau", "cao nhat")
        ):
            return QuantityType.LEADING_DIGIT
        return QuantityType.DIGIT

    # Số nguyên (không kèm "dương/âm/nguyên tố").
    if "so nguyen" in text and not any(
        keyword in text for keyword in ("nguyen duong", "nguyen am", "nguyen to")
    ):
        return QuantityType.INTEGER

    # "bao nhieu ..." thường là số đếm có thể bằng 0 (trừ một số trường hợp rõ).
    if "bao nhieu" in text:
        if any(k in text for k in ("canh", "dinh", "mat", "nguoi tham gia", "hoc sinh cua lop")):
            return QuantityType.POSITIVE_INT
        return QuantityType.NON_NEGATIVE_INT

    if _contains_any(text, _POSITIVE_INT_KEYWORDS):
        # "s? ... c?a ..." nh? "s? h?c sinh gi?i" c? th? b?ng 0; nh?ng "s? h?c sinh c?a l?p" > 0.
        if any(k in text for k in ("so cach", "so nghiem", "so phan tu")):
            return QuantityType.NON_NEGATIVE_INT
        return QuantityType.POSITIVE_INT

    if _contains_any(text, _NON_NEGATIVE_INT_KEYWORDS):
        return QuantityType.NON_NEGATIVE_INT

    if _contains_any(text, _POSITIVE_LENGTH_KEYWORDS):
        return QuantityType.POSITIVE_LENGTH

    return QuantityType.UNKNOWN


def _parse_number(raw: str) -> float | None:
    try:
        return float(raw.replace(",", "."))
    except ValueError:
        return None


def extract_bounds(question: str) -> list[Bound]:
    """Trích các điều kiện khoảng đơn giản như ``x > 2``, ``0 <= x <= 1``.

    Chỉ trả về các ràng buộc parse chắc chắn; không đoán.
    """

    text = normalize_text(question)
    bounds: list[Bound] = []

    # Dạng 0 <= x <= 1 hoặc 0 < x < 1.
    for match in re.finditer(
        r"(?P<low>-?\d+(?:[.,]\d+)?)\s*(?P<lop><=|<)\s*"
        r"(?P<var>[a-zA-Z])\b\s*(?P<hop><=|<)\s*(?P<high>-?\d+(?:[.,]\d+)?)",
        text,
    ):
        low = _parse_number(match.group("low"))
        high = _parse_number(match.group("high"))
        if low is None or high is None:
            continue
        bounds.append(
            Bound(
                var=match.group("var"),
                low=low,
                low_inclusive=match.group("lop") == "<=",
                high=high,
                high_inclusive=match.group("hop") == "<=",
            )
        )

    # Dạng x > 2, x >= 2, x < 2, x <= 2.
    for match in re.finditer(
        r"\b(?P<var>[a-zA-Z])\s*(?P<op><=|>=|<|>)\s*(?P<value>-?\d+(?:[.,]\d+)?)\b",
        text,
    ):
        value = _parse_number(match.group("value"))
        if value is None:
            continue
        op = match.group("op")
        if op in (">", ">="):
            bounds.append(
                Bound(
                    var=match.group("var"),
                    low=value,
                    low_inclusive=op == ">=",
                )
            )
        else:
            bounds.append(
                Bound(
                    var=match.group("var"),
                    high=value,
                    high_inclusive=op == "<=",
                )
            )

    # Dạng x thuộc [a; b] / (a; b).
    for match in re.finditer(
        r"\b(?P<var>[a-zA-Z])\s*(?:thuoc|in)\s*"
        r"(?P<open>[\[(])\s*(?P<low>-?\d+(?:[.,]\d+)?)\s*[;,]\s*"
        r"(?P<high>-?\d+(?:[.,]\d+)?)\s*(?P<close>[\])])",
        text,
    ):
        low = _parse_number(match.group("low"))
        high = _parse_number(match.group("high"))
        if low is None or high is None:
            continue
        bounds.append(
            Bound(
                var=match.group("var"),
                low=low,
                low_inclusive=match.group("open") == "[",
                high=high,
                high_inclusive=match.group("close") == "]",
            )
        )

    return bounds


def _extract_water_speed(text: str) -> float | None:
    """Lấy vận tốc dòng nước/nước chảy nếu đề ghi rõ dạng số."""

    match = re.search(
        r"van toc (?:cua )?(?:dong )?nuoc\s*(?:la|bang|=)?\s*(\d+(?:[.,]\d+)?)",
        text,
    )
    if not match:
        return None
    return _parse_number(match.group(1))


def _find_parameter_var(normalized: str) -> str:
    """Trích tên tham số từ normalize_text. Trả chuỗi rỗng nếu không có."""
    # Ưu tiên pattern rõ ràng nhất trước
    match = _PARAMETER_VAR_RE.search(normalized)
    if match:
        for group in match.groups():
            if group:
                return group
    # Fallback: "tìm m" (không có "giá trị"), "với m", "của m"
    fallback = re.search(
        r"\btim\s+([a-z])\b"
        r"|\bvoi\s+([a-z])\b"
        r"|\bcua\s+([a-z])\b(?!.*tam giac)",
        normalized,
    )
    if fallback:
        for group in fallback.groups():
            if group:
                return group
    return ""


def _find_condition_type(normalized: str) -> tuple[str, bool]:
    """Phát hiện loại điều kiện nghiệm.

    Trả về (condition_type, distinct).
    distinct=True nếu có từ "phân biệt".
    """
    distinct = bool(re.search(r"\bphan\s+biet\b", normalized))
    for pattern, condition_name in _CONDITION_PATTERNS:
        if re.search(pattern, normalized):
            if "phan biet" in pattern:
                distinct = True
            return condition_name, distinct
    return "", False


def _parse_discrete_values(text: str) -> list[float] | None:
    """Parse đáp án dạng số rời rạc.

    Hỗ trợ:
    - "m = 1" hoặc "m = 1, m = -3"
    - "S = {1; -3}" hoặc "{1; -3}"
    - "1 hoặc -3"
    - "1; -3"
    Trả None nếu dạng khoảng liên tục (không parse được).
    """
    s = text.strip()
    if not s:
        return None
    # Khoảng liên tục: m > 2, m < 5, m in [1;3], m >= 0, ...
    if re.search(
        r"[<>]|\\in\b|\bthuoc\b|\[|\(.+;.+\)|(-\\s*infty|-\\s*∞|∞)",
        s,
    ):
        return None

    # Tập hợp: S = {1; -3} hoặc {1, -3}
    match = re.search(r"\{(.+?)\}", s)
    if match:
        raw = match.group(1)
    else:
        raw = s

    # Tách theo dấu phẩy, chấm phẩy, hoặc "hoặc"
    parts = re.split(r"\s*(?:[,;]|\bhoac\b)\s*", raw)
    values = []
    for part in parts:
        # Bỏ "m = " nếu có
        part = re.sub(r"^[a-z]\s*=\s*", "", part.strip())
        if not part:
            continue
        val = _parse_number(part)
        if val is None:
            return None
        values.append(val)
    return values if values else None


def _assignment_rhs(question: str) -> str:
    match = re.search(r"(?<![A-Za-z])([A-Za-z])\s*=\s*([^,;\n]+)", question or "")
    if not match:
        return ""
    value = re.split(
        r"\s+(?:tai|tại|voi|với|khi|biet|biết)\s+",
        match.group(2).strip(),
        maxsplit=1,
    )[0]
    return value.strip().rstrip(".")


def extract_target(question: str) -> tuple[TargetType, str]:
    """Đoán mục tiêu đề bài. Chỉ nhận khi khớp rõ, còn lại ``UNKNOWN``."""

    normalized = normalize_text(question)
    if not normalized:
        return TargetType.UNKNOWN, ""
    if any(
        re.search(pattern, normalized)
        for pattern in (
            r"\bbien luan\b",
            r"\btim\s+m\b",
            r"\btim tat ca cac gia tri\b",
            r"\bvoi gia tri nao cua\b",
            r"\btham so\s+m\b",
        )
    ):
        return TargetType.CLASSIFY, ""
    if re.search(r"\bchung minh\b|\bcmr\b", normalized):
        return TargetType.PROVE, ""
    if re.search(r"bao nhieu nghiem|so nghiem|dem so nghiem", normalized):
        return TargetType.COUNT_SOLUTIONS, ""
    if re.search(
        r"gia tri lon nhat|gia tri nho nhat|\bgtln\b|\bgtnn\b|\bcuc tri\b",
        normalized,
    ):
        return TargetType.EXTREMUM, ""
    if re.search(r"\btinh\b|gia tri bieu thuc|rut gon", normalized):
        expression = _assignment_rhs(question)
        if expression:
            return TargetType.EVALUATE_EXPR, expression
    if re.search(
        r"\btim\s+[a-z]\b|giai phuong trinh|giai he\b|nghiem cua|tim nghiem",
        normalized,
    ):
        return TargetType.SOLVE_VAR, ""
    return TargetType.UNKNOWN, ""


def extract_var_domain_hints(question: str) -> list[str]:
    """Gợi ý miền giá trị của biến từ khoá trong đề."""

    normalized = normalize_text(question)
    hints: list[str] = []
    if "nguyen duong" in normalized:
        hints.append("positive_int")
    if "tu nhien" in normalized:
        hints.append("natural")
    if "chu so" in normalized:
        hints.append("digit")
    if "so nguyen" in normalized or "gia tri nguyen" in normalized:
        hints.append("integer")
    if "so thuc" in normalized:
        hints.append("real")
    # Loại trùng nhưng giữ thứ tự.
    return list(dict.fromkeys(hints))


def detect_angle_unit(question: str) -> str:
    """Phát hiện đơn vị góc rõ ràng: ``deg`` / ``rad`` / rỗng."""

    normalized = normalize_text(question)
    if re.search(r"\bradian\b|\brad\b", normalized):
        return "rad"
    if "°" in (question or "") or re.search(r"\b\d+(?:[.,]\d+)?\s*do\b", normalized):
        return "deg"
    return ""


def extract_context(question: str) -> QuestionContext:
    normalized = normalize_text(question)
    asks_parameter = any(
        re.search(pattern, normalized) for pattern in _PARAMETER_PATTERNS
    )
    asks_boat_speed = "van toc" in normalized and any(
        keyword in normalized for keyword in ("ca no", "cano", "thuyen", "xuong may")
    )
    parameter_var = _find_parameter_var(normalized)
    condition_type, distinct = _find_condition_type(normalized)
    target_type, target_expr = extract_target(question)
    unit_mentions = extract_units(question)
    return QuestionContext(
        question=question or "",
        normalized=normalized,
        quantity=_detect_quantity(normalized),
        skip_value_check=asks_parameter,
        asks_parameter=asks_parameter,
        parameter_var=parameter_var,
        condition_type=condition_type,
        distinct=distinct,
        mentions_complex=_contains_any(normalized, _COMPLEX_KEYWORDS),
        bounds=extract_bounds(question),
        water_speed=_extract_water_speed(normalized),
        asks_boat_speed=asks_boat_speed,
        target_type=target_type,
        target_expr=target_expr,
        var_domain_hint=extract_var_domain_hints(question),
        angle_unit=detect_angle_unit(question),
        units=unit_mentions,
        mixed_units=mixed_units(unit_mentions),
    )
