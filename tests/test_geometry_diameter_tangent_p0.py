"""Hồi quy P0: đường kính AB, AC = R, tiếp tuyến tại A — đáp án đúng và không lọt mã Asymptote."""

from __future__ import annotations

import json
import math
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BACKEND_DIR = ROOT / "backend"
for _path in (str(BACKEND_DIR), str(ROOT)):
    if _path not in sys.path:
        sys.path.insert(0, _path)

import geometry_pipeline  # noqa: E402
from ai_engine.geometry.figure_templates import build_spec_from_question  # noqa: E402
from ai_engine.steps import build_solution  # noqa: E402
from ai_engine.steps.builder import from_model_answer  # noqa: E402
from geometry import assess_spec, normalize_spec  # noqa: E402
from math_utils import strip_diagram_code  # noqa: E402

DIAMETER_TANGENT_QUESTION = (
    "ình học phẳng (Góc nội tiếp và Tiếp tuyến) Cho đường tròn $(O; R)$ có đường kính $AB$. "
    "Lấy điểm $C$ nằm trên đường tròn $(O)$ sao cho $AC = R$. "
    "a) Vẽ hình minh họa và chứng minh tam giác $ABC$ vuông tại $C$. "
    "b) Tính độ dài cạnh $BC$ và số đo góc $\\widehat{ABC}$. "
    "c) Kẻ tiếp tuyến $Ax$ với đường tròn $(O)$ tại $A$ ($Ax$ nằm cùng phía với $C$ bờ $AB$). "
    "Gọi $D$ là giao điểm của tia $BC$ với tia $Ax$. Tính độ dài $AD$ theo $R$."
)

_BAD_MODEL_ANSWER = (
    "Ta có $AC = AB/2$ nên tam giác ABC cân tại A, suy ra góc ABC = 45 độ.\n"
    "[asy]\n"
    "unitsize(2 cm);\n"
    "pair A,B,C,O;\n"
    "draw(circle(O, 1));\n"
    'label("$A$", A, A);\n'
    "[/asy]\n"
    "Vậy \\boxed{45^\\circ}."
)


def test_strip_diagram_code_removes_asy_blocks_but_keeps_math():
    cleaned = strip_diagram_code(_BAD_MODEL_ANSWER)
    assert "[asy]" not in cleaned
    assert "[/asy]" not in cleaned
    assert "unitsize" not in cleaned
    assert "label(" not in cleaned
    assert "45" in cleaned
    assert "\\boxed{45^\\circ}" in cleaned

    unclosed = "Mở bài\n[asy]\npair A;\ndraw(A--B);\n"
    assert strip_diagram_code(unclosed) == "Mở bài"

    env = "\\begin{asy}\npair A;\ndraw(A--B);\n\\end{asy}\nKết quả 30 độ"
    assert strip_diagram_code(env) == "Kết quả 30 độ"


def test_model_answer_fallback_strips_diagram_code():
    answer = (
        "Bước 1: Nhận dạng bài văn.\n"
        "Ta có [asy]\npair A,B;\ndraw(A--B);\n[/asy] nội dung.\n"
        "Bước 2: Kết luận văn học."
    )
    solution = from_model_answer(answer)
    assert solution is not None
    dumped = json.dumps(solution, ensure_ascii=False)
    assert "[asy]" not in dumped
    assert "draw(" not in dumped


def test_deterministic_builder_solves_diameter_tangent_correctly():
    solution = build_solution(DIAMETER_TANGENT_QUESTION, answer=_BAD_MODEL_ANSWER)
    assert solution is not None
    assert solution["source"] == "sympy"
    assert solution["topic"] == "geometry"
    steps_text = solution["conclusion"] + " " + " ".join(
        " ".join(str(part) for part in step.get("math", [])) + " " + str(step.get("body", ""))
        for step in solution["steps"]
    )
    assert r"30^\circ" in steps_text
    assert r"R\sqrt{3}" in steps_text
    assert r"2\sqrt{3}R" in steps_text
    text = json.dumps(solution, ensure_ascii=False)
    assert "45" not in text
    assert "asy" not in text.lower()
    assert "30" in solution["conclusion"]
    assert "AD" in solution["conclusion"]


def test_diameter_tangent_figure_template_is_verified(tmp_path):
    spec = build_spec_from_question(DIAMETER_TANGENT_QUESTION)
    assert spec is not None
    normalized = normalize_spec(spec)
    assessment = assess_spec(normalized)
    assert assessment["valid"] is True
    assert (
        geometry_pipeline.spec_accuracy_issues(
            DIAMETER_TANGENT_QUESTION, normalized, assessment
        )
        == []
    )

    points = normalized["points"]
    radius = normalized["circles"][0]["radius"]
    assert math.isclose(math.dist(points["A"], points["B"]), 2 * radius)
    assert math.isclose(math.dist(points["A"], points["C"]), radius)
    assert math.isclose(math.dist(points["O"], points["C"]), radius)
    # AD là tiếp tuyến tại A: vuông góc với bán kính OA và có độ dài 2√3R/3.
    assert math.isclose(math.dist(points["A"], points["D"]), 2 * math.sqrt(3) * radius / 3)
    assert math.isclose(points["D"][0], 0.0)
    # D thuộc tia BC (B, C, D thẳng hàng).
    bx, by = points["B"]
    cx, cy = points["C"]
    dx, dy = points["D"]
    cross = (cx - bx) * (dy - by) - (cy - by) * (dx - bx)
    assert math.isclose(cross, 0.0, abs_tol=1e-9)

    result = geometry_pipeline.create_figure(
        DIAMETER_TANGENT_QUESTION, "", output_path=tmp_path / "diameter.png"
    )
    assert result["verified"] is True
    assert result["provider"] == "deterministic"
    assert result["issues"] == []
    assert (tmp_path / "diameter.png").is_file()


def test_figure_endpoint_deterministic_for_diameter_tangent(monkeypatch, tmp_path):
    from app.api import math as math_api
    from app.schemas.math import FigureRequest

    monkeypatch.setattr(geometry_pipeline, "FIGURE_DIR", tmp_path)
    response = math_api.create_figure(
        FigureRequest(question=DIAMETER_TANGENT_QUESTION)
    )
    assert response["is_geometry"] is True
    assert response["verified"] is True
    assert response["image_url"].startswith("/figures/")
    filename = response["image_url"].rsplit("/", 1)[-1]
    assert (tmp_path / filename).is_file()


def test_attach_solution_overrides_wrong_model_answer():
    from app.core.engine import _attach_solution

    result = {
        "answer": _BAD_MODEL_ANSWER,
        "final_answer": "45^\\circ",
        "provider": "local",
        "model": "local-model",
    }
    attached = _attach_solution(result, DIAMETER_TANGENT_QUESTION)
    assert attached["solution"]["source"] == "sympy"
    assert "30^\\circ" in attached["answer"]
    assert "45" not in attached["answer"]
    assert "45" not in attached["final_answer"]
    assert "asy" not in attached["answer"].lower()


def test_attach_solution_keeps_model_answer_when_no_builder():
    from app.core.engine import _attach_solution

    result = {
        "answer": "Câu trả lời model.",
        "final_answer": "model",
        "provider": "local",
    }
    attached = _attach_solution(result, "Viết một đoạn văn về mùa thu")
    assert attached["answer"] == "Câu trả lời model."
    assert attached["final_answer"] == "model"


def test_solve_math_fast_path_skips_local_model_for_geometry(monkeypatch):
    from app.core import engine

    def fail():
        raise AssertionError("Không được gọi pipeline/LLM cho bài đã có lời giải tất định")

    monkeypatch.setattr(engine, "get_pipeline", fail)
    monkeypatch.setattr(engine, "acquire_solve_slot", fail)

    payload = engine.solve_math(question=DIAMETER_TANGENT_QUESTION, use_cache=False)
    assert payload["provider"] == "deterministic_steps"
    assert payload["solution"]["source"] == "sympy"
    assert "30^\\circ" in payload["answer"]
    assert "45" not in payload["answer"]
    answer_blob = json.dumps(
        {"answer": payload["answer"], "solution": payload["solution"]},
        ensure_ascii=False,
    ).lower()
    assert "[asy]" not in answer_blob
    assert "draw(" not in answer_blob
    assert "label(" not in answer_blob

    events = list(
        engine.solve_math_stream(question=DIAMETER_TANGENT_QUESTION)
    )
    done = [event for event in events if event.get("type") == "done"][-1]
    assert done["provider"] == "deterministic_steps"
    assert "30^\\circ" in done["answer"]
    assert "45" not in done["answer"]
    assert done["solution"]["source"] == "sympy"


def test_system_prompt_bans_diagram_code():
    from prompts import SYSTEM_PROMPT

    low = SYSTEM_PROMPT.lower()
    assert "asymptote" in low
    assert "không xuất mã vẽ hình" in low
