"""Gợi ý caption + tham số what-if cho hình toán học bằng LLM.

Nguyên tắc an toàn:
- LLM chỉ đề xuất caption và khoảng giá trị tham số.
- Mọi đề xuất phải đi qua ``evaluate_spec`` (SymPy) lần cuối.
- Đề xuất không hợp lệ bị bỏ; hình nền tất định vẫn được trả về.
- Chỉ gắn ``source = "ai_verified"`` khi toàn bộ spec đã được SymPy kiểm chứng.
"""

from __future__ import annotations

import json
import math
import re
from typing import Any, Dict, Optional

from app.schemas.visualization import (
    EvaluateRequest,
    EvaluateResponse,
    FromExpressionRequest,
    VisualizationAiRequest,
)
from app.services.visualization_engine import evaluate_spec, from_expression

SYSTEM_PROMPT = (
    "Bạn là trợ lý toán học. Chỉ trả về JSON hợp lệ, không giải thích thêm. "
    "JSON gồm: {\"caption\": \"câu mô tả ngắn bằng tiếng Việt\", "
    "\"parameters\": [{\"name\": \"a\", \"value\": 1, \"min\": -5, \"max\": 5, "
    "\"step\": 0.1, \"label\": \"Hệ số a\"}]}. "
    "Chỉ dùng các tham số đã có trong biểu thức. Không bịa nghiệm hay toạ độ."
)


def _ask_ai(prompt: str) -> Dict[str, Any]:
    """Gọi LLM qua engine; tách riêng để test có thể monkeypatch."""
    try:
        from app.core.engine import quick_text

        return quick_text(
            prompt,
            system=SYSTEM_PROMPT,
            temperature=0.2,
            max_tokens=400,
            use_cache=False,
        )
    except Exception as exc:  # noqa: BLE001 - thiếu LLM không được làm hỏng endpoint
        return {"text": "", "provider": "none", "model": "", "error": str(exc)}


def _extract_json(text: str) -> Optional[dict]:
    cleaned = re.sub(r"```(?:json)?", "", text or "").strip()
    start = cleaned.find("{")
    end = cleaned.rfind("}")
    if start == -1 or end <= start:
        return None
    try:
        value = json.loads(cleaned[start : end + 1])
    except (ValueError, TypeError):
        return None
    return value if isinstance(value, dict) else None


def _finite(value: Any, fallback: float) -> Optional[float]:
    try:
        number = float(value)
    except (TypeError, ValueError):
        return None
    if not math.isfinite(number):
        return None
    return number


def suggest_visualization_with_ai(request: VisualizationAiRequest) -> EvaluateResponse:
    """Dựng hình tất định trước, sau đó áp dụng gợi ý AI đã kiểm chứng."""
    base = from_expression(
        FromExpressionRequest(
            expression=request.expression,
            kind=request.kind,
            space=request.space,
            title=request.title,
            x_expression=request.x_expression,
            y_expression=request.y_expression,
            z_expression=request.z_expression,
            t_range=request.t_range,
            u_range=request.u_range,
            v_range=request.v_range,
            include_samples=True,
        )
    )
    if base.errors:
        return base

    parameter_names = [p.name for p in base.spec.parameters]
    prompt = (
        f"Biểu thức: {request.expression}\n"
        f"Không gian: {request.space}\n"
        f"Tham số hiện có: {', '.join(parameter_names) or 'không có'}\n"
        f"Yêu cầu thêm của người học: {request.prompt or 'không có'}\n"
        "Hãy gợi ý caption ngắn và khoảng giá trị tham số phù hợp để khám phá what-if."
    )
    response = _ask_ai(prompt)
    provider = str(response.get("provider") or "")
    model = str(response.get("model") or "")
    data = _extract_json(str(response.get("text") or ""))
    if not isinstance(data, dict):
        return base

    candidate = base.spec.model_copy(deep=True)
    caption = data.get("caption")
    if isinstance(caption, str) and caption.strip():
        candidate.caption = caption.strip()[:600]

    suggested = data.get("parameters")
    applied_parameter = False
    if isinstance(suggested, list):
        for item in suggested[:8]:
            if not isinstance(item, dict):
                continue
            name = str(item.get("name") or "").strip()
            target = next((p for p in candidate.parameters if p.name == name), None)
            if target is None:
                continue
            low = _finite(item.get("min"), target.min)
            high = _finite(item.get("max"), target.max)
            value = _finite(item.get("value"), target.value)
            step = _finite(item.get("step"), target.step)
            if low is None or high is None or value is None or step is None:
                continue
            if not (low < high) or low < -100 or high > 100 or not (0 < step <= 2):
                continue
            value = min(high, max(low, value))
            target.min = low
            target.max = high
            target.value = value
            target.step = step
            label = item.get("label")
            if isinstance(label, str) and label.strip():
                target.label = label.strip()[:40]
            applied_parameter = True

    candidate.source = "ai_verified"
    result = evaluate_spec(
        EvaluateRequest(spec=candidate, parameters={}, include_samples=True)
    )
    if result.errors:
        # Đề xuất AI không hợp lệ với SymPy -> bỏ toàn bộ, trả hình tất định.
        return base

    analysis = dict(result.spec.analysis or {})
    analysis["verified_by"] = "sympy"
    if provider:
        analysis["ai_provider"] = provider[:40]
    if model:
        analysis["ai_model"] = model[:80]
    if not applied_parameter and not (candidate.caption or "").strip():
        # LLM trả JSON rỗng: không thực sự có gợi ý nào được áp dụng.
        result.spec.source = "from_expression"
        return result
    result.spec.source = "ai_verified"
    result.spec.analysis = analysis
    return result
