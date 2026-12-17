"""Vòng lặp tự sửa lỗi (self-correction / best-of-N) cho lời giải của LLM.

Ý tưởng: chạy lời giải qua pipeline kiểm tra; nếu ``FAIL`` (hoặc ``UNKNOWN``),
đưa **chính thông báo lỗi** vào prompt và yêu cầu model giải lại. Lặp tối đa
``attempts`` lần, giữ kết quả tốt nhất theo thứ tự PASS > UNKNOWN > FAIL.

Module không phụ thuộc cứng vào LLM local: caller truyền hàm ``generate``.
Nếu bỏ trống, thử dùng ``local_llm.generate`` (Qwen GGUF/transformers).
"""

from __future__ import annotations

from typing import Callable

from .answer_extractor import normalize_answer
from .pipeline import evaluate_answer
from .status import ConstraintReport, Status

_ANSWER_INSTRUCTION = (
    "Trình bày lời giải từng bước, mỗi bước một dòng. "
    "Nêu rõ điều kiện xác định (mẫu thức khác 0, biểu thức dưới căn không âm...). "
    "Đặt đáp án cuối cùng trong \\boxed{...}."
)

_RANK = {Status.PASS: 2, Status.UNKNOWN: 1, Status.FAIL: 0}


def build_solver_prompt(question: str) -> str:
    """Prompt giải bài lần đầu."""

    return (
        "Bạn là giáo viên toán, giải bài cẩn thận và chính xác.\n\n"
        f"Đề bài:\n{question}\n\n"
        f"{_ANSWER_INSTRUCTION}"
    )


def _error_lines(report: ConstraintReport) -> list[str]:
    failures = report.get_failure_reasons()
    if failures:
        return failures
    return [
        f"[{item.rule_id}] {item.message}"
        for item in report.results
        if item.status is Status.UNKNOWN and item.message
    ]


def build_retry_prompt(
    question: str,
    solution: str,
    report: ConstraintReport,
    *,
    attempt: int = 1,
) -> str:
    """Prompt giải lại, kèm danh sách lỗi cụ thể của lần trước."""

    errors = _error_lines(report)
    error_block = "\n".join(f"- {line}" for line in errors) or "- Chưa xác minh được đáp án."
    return (
        f"Lời giải lần {attempt} của bạn CHƯA đạt kiểm tra tự động.\n\n"
        f"Đề bài:\n{question}\n\n"
        f"Lời giải trước:\n{solution}\n\n"
        f"Lỗi cần sửa:\n{error_block}\n\n"
        "Hãy giải lại từ đầu và sửa đúng các lỗi trên. "
        f"{_ANSWER_INSTRUCTION}"
    )


def _local_generator(prompt: str) -> str:
    """Bộ sinh mặc định: dùng ``local_llm.generate`` nếu khả dụng."""

    try:
        from local_llm import generate as local_generate
    except Exception as exc:  # noqa: BLE001
        raise RuntimeError("Không có hàm generate được truyền vào.") from exc
    result = local_generate(
        [
            {"role": "system", "content": "Bạn là trợ lý toán học chính xác."},
            {"role": "user", "content": prompt},
        ]
    )
    return getattr(result, "text", str(result))


def _make_validator(question: str, variable, roots, validate):
    if validate is not None:
        return validate

    def _validate(raw_output: str) -> dict:
        normalized = normalize_answer(raw_output)
        answer = normalized["normalized"] if normalized["success"] else raw_output
        report = evaluate_answer(
            question,
            answer,
            roots=roots,
            solution=raw_output,
            variable=variable,
        )
        return {"report": report, "answer": answer, "normalized": normalized}

    return _validate


def solve_with_self_correction(
    question: str,
    generate: Callable[[str], str] | None = None,
    *,
    attempts: int = 2,
    variable: str | None = None,
    roots: list | None = None,
    validate: Callable[[str], dict] | None = None,
) -> dict:
    """Giải bài, kiểm tra, và tự sửa tối đa ``attempts`` lần.

    Trả về::

        {
            "success": bool,            # có lần nào PASS không
            "attempts_used": int,
            "best_output": str,
            "best_status": "PASS"/"UNKNOWN"/"FAIL",
            "best_report": ConstraintReport,
            "best_answer": str,
            "history": [{"attempt", "prompt", "output", "status", "errors"}],
        }
    """

    generator = generate or _local_generator
    validator = _make_validator(question, variable, roots, validate)
    attempts = max(int(attempts), 1)

    prompt = build_solver_prompt(question)
    history: list[dict] = []
    best: dict | None = None
    best_rank = -1

    for attempt in range(1, attempts + 1):
        raw_output = generator(prompt)
        raw_output = raw_output if isinstance(raw_output, str) else str(raw_output)
        evaluated = validator(raw_output)
        report = evaluated["report"]
        status = report.overall_status
        rank = _RANK.get(status, 0)

        history.append(
            {
                "attempt": attempt,
                "prompt": prompt,
                "output": raw_output,
                "status": status.value,
                "errors": _error_lines(report),
            }
        )
        if rank > best_rank:
            best_rank = rank
            best = {
                "best_output": raw_output,
                "best_status": status.value,
                "best_report": report,
                "best_answer": evaluated.get("answer", ""),
            }
        if status is Status.PASS:
            break
        if attempt < attempts:
            prompt = build_retry_prompt(question, raw_output, report, attempt=attempt)

    assert best is not None
    return {
        "success": best["best_status"] == Status.PASS.value,
        "attempts_used": len(history),
        **best,
        "history": history,
    }


__all__ = [
    "build_retry_prompt",
    "build_solver_prompt",
    "solve_with_self_correction",
]
