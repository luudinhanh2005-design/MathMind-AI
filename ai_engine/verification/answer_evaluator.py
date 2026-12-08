"""Đánh giá câu trả lời toán học trước khi quyết định retry/cloud.

Không dùng "confidence" do model tự khai báo. Chỉ dùng tín hiệu kiểm chứng được:
- có đáp án cuối hay không
- SymPy verifier (verified / failed / unverified)
- answer linter (lỗi chắc chắn)
- độ đầy đủ của lời giải (số bước, bị cắt)
- đối chiếu với math tool tất định (nếu có)
"""

from __future__ import annotations

import dataclasses
import re
from typing import Any

PASS = "PASS"
NEED_RETRY = "NEED_RETRY"
NEED_CLOUD_FALLBACK = "NEED_CLOUD_FALLBACK"
FAILED = "FAILED"


@dataclasses.dataclass
class EvaluationResult:
    status: str
    score: float
    reasons: list[str]
    checks: list[dict[str, Any]]
    needs_cloud: bool
    needs_retry: bool
    mode: str
    tool_verified: bool = False

    def to_dict(self) -> dict[str, Any]:
        return {
            "status": self.status,
            "score": round(self.score, 3),
            "reasons": self.reasons,
            "checks": self.checks,
            "needs_cloud": self.needs_cloud,
            "needs_retry": self.needs_retry,
            "mode": self.mode,
            "tool_verified": self.tool_verified,
        }


def _verification_status(verification: Any) -> str:
    if verification is None:
        return ""
    if isinstance(verification, dict):
        return str(verification.get("status", "") or "").lower()
    return str(getattr(verification, "status", "") or "").lower()


def _step_count(text: str) -> int:
    lines = [line.strip() for line in text.splitlines() if line.strip()]
    explicit = len(
        re.findall(r"(?m)^\s*(?:Bước\s*)?\d+[\.\):\-]", text, flags=re.IGNORECASE)
    )
    math_lines = len(re.findall(r"[=<>≈⇒→]", text))
    return max(explicit, min(len(lines), math_lines))


def _looks_like_answer_only(text: str, final_answer: str) -> bool:
    clean = re.sub(r"\s+", " ", text).strip()
    return bool(final_answer) and len(clean) <= len(final_answer) + 24


def evaluate(
    *,
    question: str,
    answer: str,
    final_answer: str = "",
    verification: Any = None,
    mode: str = "solve",
    truncated: bool = False,
    tool_result: dict[str, Any] | None = None,
    retry_count: int = 0,
    max_retries: int = 1,
    min_steps: int = 2,
) -> EvaluationResult:
    answer = str(answer or "").strip()
    final_answer = str(final_answer or "").strip()
    mode = str(mode or "solve").strip().lower()
    ver_status = _verification_status(verification)
    checks: list[dict[str, Any]] = []
    reasons: list[str] = []
    score = 0.0
    tool_verified = False

    def add(name: str, ok: bool, weight: float, detail: str) -> None:
        nonlocal score
        checks.append(
            {
                "name": name,
                "ok": bool(ok),
                "weight": weight,
                "detail": detail,
            }
        )
        if ok:
            score += weight

    add("has_answer", bool(answer), 0.20, "Có nội dung lời giải" if answer else "Rỗng")
    if not answer:
        return EvaluationResult(
            FAILED,
            0.0,
            ["Câu trả lời rỗng"],
            checks,
            needs_cloud=False,
            needs_retry=False,
            mode=mode,
        )

    requires_final = mode in {"solve", "challenge"}
    add(
        "has_final_answer",
        bool(final_answer) if requires_final else True,
        0.25,
        "Có đáp án cuối" if final_answer else "Thiếu đáp án cuối",
    )
    if not requires_final:
        # hint/learn/practice/check không bắt buộc \boxed.
        score += 0.0

    add("not_truncated", not truncated, 0.10, "Không bị cắt" if not truncated else "Output bị cắt")
    steps = _step_count(answer)
    add(
        "step_completeness",
        steps >= min_steps or mode in {"hint", "check"},
        0.10,
        f"{steps} bước/tín hiệu biến đổi (yêu cầu {min_steps})",
    )

    if tool_result:
        tool_answer = str(tool_result.get("answer", "") or "").strip()
        if tool_answer:
            try:
                from math_utils import answers_equivalent

                tool_verified = bool(
                    final_answer and answers_equivalent(tool_answer, final_answer)
                )
            except Exception:  # noqa: BLE001
                tool_verified = False
            add(
                "math_tool_consistency",
                tool_verified,
                0.20,
                (
                    "Đáp án khớp math tool tất định"
                    if tool_verified
                    else f"Math tool cho {tool_answer!r}, model cho {final_answer!r}"
                ),
            )

    if ver_status == "verified":
        add("sympy_verification", True, 0.35, "SymPy xác nhận đáp án")
    elif ver_status == "failed":
        add("sympy_verification", False, 0.35, "SymPy báo đáp án sai")
        reasons.append("SymPy kiểm chứng thất bại")
    elif ver_status == "unverified":
        checks.append(
            {
                "name": "sympy_verification",
                "ok": True,
                "weight": 0.0,
                "detail": "SymPy không đủ dữ kiện để kết luận (không phải lỗi)",
            }
        )
    else:
        checks.append(
            {
                "name": "sympy_verification",
                "ok": False,
                "weight": 0.0,
                "detail": "Chưa có kết quả kiểm chứng",
            }
        )

    linter_issues: list[str] = []
    try:
        from answer_linter import lint_answer

        linter_issues = lint_answer(question, final_answer)
    except Exception:  # noqa: BLE001
        linter_issues = []
    add(
        "answer_linter",
        not linter_issues,
        0.10,
        "; ".join(linter_issues) if linter_issues else "Không có lỗi chắc chắn",
    )
    if linter_issues:
        reasons.append("; ".join(linter_issues))

    if requires_final and final_answer and _looks_like_answer_only(answer, final_answer):
        # Chỉ trừ điểm nhẹ; lý do được ghi ở bước quyết định bên dưới.
        score = max(0.0, score - 0.1)

    # Quyết định.
    if truncated:
        reasons.append("Output bị cắt trước khi hoàn thành")
        status = NEED_RETRY if retry_count < max_retries else NEED_CLOUD_FALLBACK
    elif ver_status == "failed":
        status = NEED_RETRY if retry_count < max_retries else NEED_CLOUD_FALLBACK
    elif linter_issues:
        status = NEED_RETRY if retry_count < max_retries else NEED_CLOUD_FALLBACK
    elif requires_final and not final_answer and not tool_verified:
        reasons.append("Thiếu đáp án cuối trong \\boxed{}")
        status = NEED_RETRY if retry_count < max_retries else NEED_CLOUD_FALLBACK
    elif (
        requires_final
        and _looks_like_answer_only(answer, final_answer)
        and not tool_verified
    ):
        # Chỉ coi là thiếu bước khi lời giải gần như chỉ có đáp án. Bài tự luận
        # dài (kể cả word problem không có nhiều dấu "=") không bị phạt oan.
        reasons.append("Lời giải quá ngắn, có thể chỉ là đáp án")
        status = NEED_RETRY if retry_count < max_retries else NEED_CLOUD_FALLBACK
    elif ver_status == "verified" or tool_verified:
        status = PASS
    else:
        # unverified không đồng nghĩa sai: verifier không xử lý được word problem.
        status = PASS
        reasons.append("Chưa kiểm chứng tự động được, nhưng không phát hiện lỗi chắc chắn")

    if status == PASS and ver_status != "verified" and not tool_verified:
        score = min(score, 0.79)
    return EvaluationResult(
        status=status,
        score=min(1.0, score),
        reasons=reasons,
        checks=checks,
        needs_cloud=status == NEED_CLOUD_FALLBACK,
        needs_retry=status == NEED_RETRY,
        mode=mode,
        tool_verified=tool_verified,
    )


def evaluate_cloud(
    *,
    question: str,
    answer: str,
    final_answer: str = "",
    verification: Any = None,
    mode: str = "solve",
    truncated: bool = False,
) -> EvaluationResult:
    """Cloud answer vẫn phải qua kiểm chứng; không tin model tự khai báo."""
    result = evaluate(
        question=question,
        answer=answer,
        final_answer=final_answer,
        verification=verification,
        mode=mode,
        truncated=truncated,
        retry_count=99,
        max_retries=0,
    )
    if _verification_status(verification) == "failed":
        result.status = FAILED
        result.needs_cloud = False
        result.needs_retry = False
        result.reasons.append("Cloud trả đáp án sai theo SymPy; không chấp nhận")
    return result
