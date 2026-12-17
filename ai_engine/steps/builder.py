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
    precalculus_graph,
    probability,
    quadratic,
)
from ai_engine.steps.normalize import make_solution, normalize_text, step
from ai_engine.steps.verify import annotate_step_warnings
from math_utils import strip_diagram_code

_BUILDERS = (
    number_theory.build,
    calculus.build,
    probability.build,
    geometry.build,
    precalculus_graph.build,
    advanced_multistep.build,
    quadratic.build,
    arithmetic.build,
)

_STEP_MARKER_RE = re.compile(
    r"^\s*(?:bước|step)\s*(\d+)\s*[:.)\-–]?\s*(.*)$", re.IGNORECASE
)
_NUMBERED_RE = re.compile(r"^\s*(\d+)\s*[.)]\s+(.*)$")
_MATH_BLOCK_RE = re.compile(r"\$\$(.+?)\$\$|\$(.+?)\$", re.DOTALL)

# Vietnamese/English uppercase letters (with common diacritics) for sentence boundary detection.
_SENTENCE_START_RE = re.compile(r"[A-Z\u00C0-\u00DE\u0100-\u012F\u0130\u0132\u013A\u014C\u016A\u017D\u017F\u01A0\u01AF\u01B3]")
_MATH_INLINE_RE = re.compile(r"\$[^$\n]*\$")
_MATH_DISPLAY_RE = re.compile(r"\$\$[\s\S]*?\$\$")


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


def _extract_boxed_content(expr: str, start: int) -> str | None:
    """Lay noi dung trong \boxed{...} bat dau tai vi tri start, ho tro ngoac nhon."""
    depth = 0
    i = start
    while i < len(expr):
        ch = expr[i]
        if ch == '{':
            depth += 1
        elif ch == '}':
            depth -= 1
            if depth == 0:
                return expr[start + 1 : i].strip()
        i += 1
    return None


def _extract_boxed_answer(math_exprs: list[str]) -> str | None:
    """Trich xuat cau tra loi cuoi cung tu cac bieu thuc toan (tu \boxed{...}, ho tro ngoac nhon)."""
    last_boxed: str | None = None
    for expr in math_exprs:
        idx = 0
        while True:
            idx = expr.find("\boxed{", idx)
            if idx < 0:
                break
            content = _extract_boxed_content(expr, idx + 7)  # skip "\boxed{"
            if content is not None:
                last_boxed = content
            idx += 1
    if last_boxed:
        return last_boxed
    # Fallback: tra ve bieu thuc toan cuoi cung neu khong co boxed
    if math_exprs:
        return math_exprs[-1].strip()
    return None


def _extract_math(body: str) -> list[str]:
    items: list[str] = []
    for match in _MATH_BLOCK_RE.finditer(body):
        value = (match.group(1) or match.group(2) or "").strip()
        if value:
            items.append(value)
    return items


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
    chunks: list[tuple[int, str]] = []
    current_index: int | None = None
    current_lines: list[str] = []

    def flush() -> None:
        nonlocal current_index, current_lines
        if current_index is not None:
            body = "\n".join(current_lines).strip()
            if body:
                chunks.append((current_index, body))
        current_index = None
        current_lines = []

    for line in lines:
        marker = _STEP_MARKER_RE.match(line)
        if marker is None:
            marker = _NUMBERED_RE.match(line)
        if marker is not None:
            flush()
            current_index = int(marker.group(1))
            current_lines = [marker.group(2).strip()]
        elif current_index is not None:
            current_lines.append(line)
    flush()

    # Có thể model viết tất cả trên một dòng: "Bước 1: ... Bước 2: ..."
    if len(chunks) < 2:
        inline = re.split(r"(?=(?:Bước|Step)\s*\d+\s*[:.)])", text, flags=re.IGNORECASE)
        inline = [part.strip() for part in inline if part.strip()]
        if len(inline) >= 2:
            chunks = []
            for index, part in enumerate(inline, start=1):
                body = re.sub(
                    r"^(?:Bước|Step)\s*\d+\s*[:.)\-–]?\s*",
                    "",
                    part,
                    flags=re.IGNORECASE,
                ).strip()
                if body:
                    chunks.append((index, body))

    # Fallback: split model answer by sentence boundaries when no step markers exist
    if len(chunks) < 2:
        sentence_steps = _split_into_sentences(text)
        if len(sentence_steps) >= 2:
            chunks = [(i + 1, body) for i, body in enumerate(sentence_steps)]
        else:
            return None

    steps: list[dict] = []
    for order, (_, body) in enumerate(chunks, start=1):
        math = _extract_math(body)
        clean_body = _MATH_BLOCK_RE.sub("", body).strip()
        clean_body, degenerated = _cut_repetition(clean_body)
        if not clean_body and math:
            clean_body = "Thực hiện phép biến đổi."
        title = ""
        first_line = clean_body.splitlines()[0].strip()
        if 0 < len(first_line) <= 60 and first_line.endswith(":"):
            title = first_line.rstrip(":").strip()
            clean_body = "\n".join(clean_body.splitlines()[1:]).strip()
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

    # Lay dap an cuoi cung tu bieu thuc toan (boxed hoac bieu thuc cuoi cung)
    all_math: list[str] = []
    for st in steps:
        all_math.extend(st.get("math", []))
    boxed_answer = _extract_boxed_answer(all_math)
    if boxed_answer:
        conclusion = "$" + boxed_answer + "$"
    elif steps:
        conclusion = steps[-1]["body"]
    else:
        conclusion = ""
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
        for builder in _BUILDERS:
            try:
                solution = builder(text)
            except Exception:  # noqa: BLE001 - builder lỗi không được làm hỏng request
                solution = None
            if solution and solution.get("steps"):
                return solution
    if allow_model_fallback:
        return from_model_answer(answer)
    return None
