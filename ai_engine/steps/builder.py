"""Điều phối builder bước tất định và fallback tách bước từ lời giải model."""

from __future__ import annotations

import re

from collections import Counter

from ai_engine.steps import (
    advanced_multistep,
    arithmetic,
    calculus,
    geometry,
    number_theory,
    parameter,
    precalculus_graph,
    probability,
    quadratic,
)

_THIN_ONLY_BUILDERS = frozenset(
    {probability.build, precalculus_graph.build, quadratic.build}
)
from ai_engine.steps.normalize import make_solution, normalize_text, step
from ai_engine.steps.verify import annotate_step_warnings
from math_utils import extract_boxed, strip_diagram_code

_BUILDERS = (
    parameter.build,
    number_theory.build,
    calculus.build,
    probability.build,
    geometry.build,
    precalculus_graph.build,
    advanced_multistep.build,
    quadratic.build,
    arithmetic.build,
)

# Ba builder này chọn dạng bài theo từ khoá, nên dễ giải một mảnh của bài word
# problem dài. Chúng chỉ được nhận bài khi đề ngắn và gần như thuần công thức.
_THIN_ONLY_BUILDERS = frozenset(
    {probability.build, precalculus_graph.build, quadratic.build}
)

_STEP_MARKER_RE = re.compile(
    r"^(?:bước|step)\s*(\d+)\s*[:.)\-–]?\s*(.*)$", re.IGNORECASE
)
_NUMBERED_RE = re.compile(r"^(\d+)\s*[.)]\s+(.*)$")
_MATH_BLOCK_RE = re.compile(
    r"\$\$(.+?)\$\$|\\\[(.+?)\\\]|\\\((.+?)\\\)|\$(.+?)\$", re.DOTALL
)

# Vietnamese/English uppercase letters (with common diacritics) for sentence boundary detection.
_SENTENCE_START_RE = re.compile(r"[A-Z\u00C0-\u00DE\u0100-\u012F\u0130\u0132\u013A\u014C\u016A\u017D\u017F\u01A0\u01AF\u01B3]")
_MATH_INLINE_RE = re.compile(r"\$[^$\n]*\$|\\\([\s\S]*?\\\)")
_MATH_DISPLAY_RE = re.compile(r"\$\$[\s\S]*?\$\$|\\\[[\s\S]*?\\\]")


def _protect_math(text: str) -> tuple[str, dict[str, str]]:
    placeholders: dict[str, str] = {}
    idx = 0

    def repl(m):
        nonlocal idx
        key = f"__MATH{idx}__"
        idx += 1
        placeholders[key] = m.group(0)
        return key

    protected = _MATH_DISPLAY_RE.sub(repl, text)
    protected = _MATH_INLINE_RE.sub(repl, protected)
    return protected, placeholders


def _restore_math(text: str, placeholders: dict[str, str]) -> str:
    for key, val in placeholders.items():
        text = text.replace(key, val)
    return text


def _split_into_sentences(text: str) -> list[str]:
    if not text or not text.strip():
        return []
    protected, placeholders = _protect_math(text.strip())
    # Sentence boundary: punctuation (.!?) followed by whitespace and an uppercase letter.
    parts = re.split(r"(?<=[.!?])\s+(?=[A-Z\u00C0-\u00DE\u0100-\u012F\u0130\u0132\u013A\u014C\u016A\u017D\u017F\u01A0\u01AF\u01B3])", protected)
    sentences = []
    for part in parts:
        part = _restore_math(part, placeholders).strip()
        if part:
            sentences.append(part)
    return sentences


def _match_step_marker(line: str) -> tuple[int, str, bool] | None:
    """Nhận dạng dòng mở đầu bước, kể cả heading markdown in đậm.

    Trả ``(số_bước, phần_còn_lại, có_định_dạng_đậm?)``. Hỗ trợ các dạng model
    hay sinh: ``Bước 1: ...``, ``**Bước 1: ...**``, ``**Bước 1:** ...``,
    ``Bước 1: **...**``, ``## Bước 1: ...`` và danh sách ``1. ...``.
    """
    raw = line.strip()
    if not raw:
        return None
    candidate = re.sub(r"^#{1,6}\s*", "", raw).strip()
    bold = False
    if candidate.startswith("**"):
        bold = True
        candidate = candidate[2:].lstrip()
    match = _STEP_MARKER_RE.match(candidate)
    if match is None:
        match = _NUMBERED_RE.match(candidate)
    if match is None:
        return None
    rest = match.group(2).strip()
    if rest.startswith("**"):
        bold = True
        rest = rest[2:].lstrip()
    if rest.endswith("**"):
        bold = True
        rest = rest[:-2].rstrip()
    return int(match.group(1)), rest, bold


def _extract_math(body: str) -> list[str]:
    items: list[str] = []
    for match in _MATH_BLOCK_RE.finditer(body):
        for group in match.groups():
            if group is None:
                continue
            value = group.strip()
            if value:
                items.append(value)
            break
    return items


def _strip_math_delimiters(expr: str) -> str:
    value = str(expr or "").strip()
    for left, right in (("$$", "$$"), (r"\[", r"\]"), (r"\(", r"\)"), ("$", "$")):
        if value.startswith(left) and value.endswith(right) and len(value) >= len(left) + len(right):
            return value[len(left) : -len(right)].strip()
    return value


def _is_meaningful_answer_expr(expr: str) -> bool:
    """Loại các token toán rời rạc như ``h``, ``V``, ``ABC`` khỏi ứng viên kết luận."""
    value = _strip_math_delimiters(expr).strip()
    if not value:
        return False
    compact = re.sub(
        r"\\(?:left|right|,|;|!|quad|qquad|displaystyle)\b|\\(?:left|right)[()\[\]]|\\text\{[^{}]*\}",
        "",
        value,
    )
    compact = re.sub(r"\s+", "", compact).rstrip(".,;:")
    if not compact:
        return False
    if compact in {r"\pi", r"\infty"}:
        return True
    # Một biến/ký hiệu đơn thuần không phải là kết quả cuối cùng.
    if re.fullmatch(r"[A-Za-z]+(?:_\{?[A-Za-z0-9]+\}?)?", compact):
        return False
    return bool(
        re.search(r"[0-9=<>+\-*/^]", compact)
        or any(token in compact for token in (r"\frac", r"\sqrt", r"\pi", r"\infty"))
    )


def _body_fallback_conclusion(steps: list[dict]) -> str:
    if not steps:
        return ""
    body = str(steps[-1].get("body") or "").strip()
    lines = [line.strip() for line in body.splitlines() if line.strip()]
    if not lines:
        return ""
    last = lines[-1]
    if last.endswith((":", ",", ";")):
        return ""
    return last if len(last) <= 300 else ""


_MAX_NGRAM_REPEAT = 8


def _cut_repetition(text: str) -> tuple[str, bool]:
    """Cắt đoạn lặp bất thường do model thoái hoá; trả ``(text, đã cắt?)``.

    - Bỏ các dòng giống hệt nhau liền kề.
    - Nếu một cụm 3 từ vừa lặp nhiều lần vừa chiếm tỉ lệ lớn trong đoạn văn,
      cắt tại chỗ bắt đầu lặp thừa (tránh cắt oan lời giải dài hợp lệ).
    """
    lines = text.splitlines()
    deduped: list[str] = []
    repeated = False
    for line in lines:
        if deduped and line.strip() and line.strip() == deduped[-1].strip():
            repeated = True
            continue
        deduped.append(line)
    cleaned = "\n".join(deduped)

    words = cleaned.split()
    if len(words) < 60:
        return cleaned, repeated
    grams = [tuple(words[index : index + 3]) for index in range(len(words) - 2)]
    counts = Counter(grams)
    if not counts:
        return cleaned, repeated
    worst, worst_count = counts.most_common(1)[0]
    if worst_count <= _MAX_NGRAM_REPEAT or worst_count <= 0.1 * len(grams):
        return cleaned, repeated
    seen = 0
    for index, gram in enumerate(grams):
        if gram != worst:
            continue
        seen += 1
        if seen > _MAX_NGRAM_REPEAT:
            cleaned = " ".join(words[:index]).rstrip(" .,;:-") + " …"
            return cleaned, True
    return cleaned, repeated


def from_model_answer(answer: str) -> dict | None:
    """Tách các bước đã có trong lời giải model, không thêm/bớt nội dung.

    Chỉ nhận khi lời giải có ít nhất hai bước được đánh dấu rõ ràng. Nếu model
    viết một đoạn văn liền mạch, trả ``None`` để frontend dùng ``answer`` gốc.
    """
    text = strip_diagram_code(str(answer or "")).strip()
    if not text:
        return None

    lines = [line.rstrip() for line in text.splitlines()]
    chunks: list[tuple[int, str, bool]] = []
    current_index: int | None = None
    current_bold = False
    current_lines: list[str] = []

    def flush() -> None:
        nonlocal current_index, current_bold, current_lines
        if current_index is not None:
            body = "\n".join(current_lines).strip()
            if body:
                chunks.append((current_index, body, current_bold))
        current_index = None
        current_bold = False
        current_lines = []

    for line in lines:
        marker = _match_step_marker(line)
        if marker is not None:
            flush()
            current_index, rest, current_bold = marker
            current_lines = [rest] if rest else []
        elif current_index is not None:
            current_lines.append(line)
    flush()

    # Có thể model viết tất cả trên một dòng: "Bước 1: ... Bước 2: ..."
    if len(chunks) < 2:
        inline = re.split(
            r"(?=(?:\*\*\s*)?(?:Bước|Step)\s*\d+\s*[:.)])",
            text,
            flags=re.IGNORECASE,
        )
        inline_chunks: list[tuple[int, str, bool]] = []
        for part in inline:
            part = part.strip()
            if not part:
                continue
            part_lines = part.splitlines()
            marker = _match_step_marker(part_lines[0])
            if marker is None:
                continue
            index, rest, bold = marker
            body_lines = ([rest] if rest else []) + part_lines[1:]
            body = "\n".join(body_lines).strip()
            if body:
                inline_chunks.append((index, body, bold))
        if len(inline_chunks) >= 2:
            chunks = inline_chunks

    # Fallback: split model answer by sentence boundaries when no step markers exist
    if len(chunks) < 2:
        sentence_steps = _split_into_sentences(text)
        if len(sentence_steps) >= 2:
            chunks = [(i + 1, body, False) for i, body in enumerate(sentence_steps)]
        else:
            return None

    steps: list[dict] = []
    for order, (_, body, bold_heading) in enumerate(chunks, start=1):
        math = _extract_math(body)
        clean_body = _MATH_BLOCK_RE.sub("", body).strip()
        clean_body, degenerated = _cut_repetition(clean_body)
        title = ""
        if clean_body:
            body_lines = clean_body.splitlines()
            first_line = body_lines[0].strip()
            if 0 < len(first_line) <= 80 and (bold_heading or first_line.endswith(":")):
                title = first_line.rstrip(":").strip()
                clean_body = "\n".join(body_lines[1:]).strip()
        if not clean_body and math and not title:
            clean_body = "Thực hiện phép biến đổi."
        new_step = step(
            order=order,
            title=title,
            body=clean_body,
            math=math,
            kind="model",
            concept="",
            hints=[],
        )
        if degenerated:
            new_step["warning"] = (
                "Đoạn văn bản bị lặp bất thường đã được cắt bớt; "
                "lời giải model có thể không đáng tin."
            )
        steps.append(new_step)

    # Kết luận: ưu tiên \boxed{...}; nếu không có, chọn biểu thức có ý nghĩa
    # (tránh token rời như "h", "V", "ABC" bị lấy nhầm làm đáp án cuối).
    boxed_answer = extract_boxed(text)
    if boxed_answer:
        conclusion = "$" + boxed_answer + "$"
    else:
        all_math: list[str] = []
        for st in steps:
            all_math.extend(st.get("math", []))
        meaningful = [expr for expr in all_math if _is_meaningful_answer_expr(expr)]
        if meaningful:
            conclusion = "$" + _strip_math_delimiters(meaningful[-1]) + "$"
        elif all_math:
            conclusion = ""
        else:
            conclusion = _body_fallback_conclusion(steps)
    return annotate_step_warnings(
        make_solution(
            topic="general",
            topic_label="Lời giải",
            title="Lời giải từng bước",
            steps=steps,
            conclusion=conclusion,
            source="model",
        )
    )


def build_solution(
    question: str,
    answer: str = "",
    *,
    allow_model_fallback: bool = True,
) -> dict | None:
    """Trả lời giải từng bước hoặc ``None`` nếu không đủ chắc chắn."""
    text = normalize_text(question)
    if text:
        from verifier import asks_derived_quantity, is_thin_question

        if asks_derived_quantity(question):
            return from_model_answer(answer) if allow_model_fallback else None

        thin = is_thin_question(question)
        for builder in _BUILDERS:
            if not thin and builder in _THIN_ONLY_BUILDERS:
                continue
            try:
                solution = builder(text)
            except Exception:  # noqa: BLE001 - builder lỗi không được làm hỏng request
                solution = None
            if solution and solution.get("steps"):
                return solution
    if allow_model_fallback:
        return from_model_answer(answer)
    return None
