"""Kiểm chứng hình vẽ trước khi giải: chỉ trả hình khi khớp dữ kiện đề bài."""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
BACKEND_DIR = ROOT / "backend"
for _path in (str(BACKEND_DIR), str(ROOT)):
    if _path not in sys.path:
        sys.path.insert(0, _path)

import geometry_pipeline  # noqa: E402
from geometry import (  # noqa: E402
    GeometrySpecError,
    assess_spec,
    normalize_spec,
)
from ai_engine.geometry.figure_templates import build_spec_from_question  # noqa: E402

RIGHT_TRIANGLE_QUESTION = (
    "Cho tam giác ABC vuông tại A có AB = 6 cm, AC = 8 cm. "
    "Kẻ đường cao AH (H thuộc BC). "
    "a) Vẽ hình minh họa bài toán (ký hiệu đầy đủ các góc vuông) "
    "và tính độ dài cạnh huyền BC. "
    "b) Tính độ dài đường cao AH và đoạn thẳng BH."
)

TRIANGLE_MEDIAN_QUESTION = (
    "Cho tam giác ABC vuông tại A có AB = 6 cm, AC = 8 cm. "
    "Gọi M là trung điểm của BC. Tính độ dài AM."
)


class _FakeResult:
    def __init__(self, text: str):
        self.text = text
        self.provider = "fake"
        self.model = "fake-model"
        self.cached = False


def _good_median_spec() -> str:
    return json.dumps(
        {
            "title": "Tam giác ABC vuông tại A, trung tuyến AM",
            "points": {"A": [0, 0], "B": [6, 0], "C": [0, 8], "M": [3, 4]},
            "segments": [
                ["A", "B"],
                ["A", "C"],
                ["B", "C"],
                ["A", "M"],
            ],
            "marks": [
                {"type": "right_angle", "vertex": "A", "rays": ["AB", "AC"]}
            ],
            "constraints": [
                {"type": "distance", "a": "A", "b": "B", "value": 6},
                {"type": "distance", "a": "A", "b": "C", "value": 8},
                {"type": "midpoint", "point": "M", "of": ["B", "C"]},
                {"type": "perpendicular", "segments": [["A", "B"], ["A", "C"]]},
            ],
        }
    )


def _bad_median_spec() -> str:
    return json.dumps(
        {
            "title": "Tam giác ABC vuông tại A, trung tuyến AM",
            "points": {"A": [0, 0], "B": [5, 0], "C": [0, 8], "M": [2.5, 4]},
            "segments": [["A", "B"], ["A", "C"], ["B", "C"], ["A", "M"]],
            "marks": [],
            "constraints": [
                {"type": "distance", "a": "A", "b": "B", "value": 5},
                {"type": "distance", "a": "A", "b": "C", "value": 8},
                {"type": "midpoint", "point": "M", "of": ["B", "C"]},
                {"type": "perpendicular", "segments": [["A", "B"], ["A", "C"]]},
            ],
        }
    )


def test_valid_template_has_no_accuracy_issue():
    spec = normalize_spec(build_spec_from_question(RIGHT_TRIANGLE_QUESTION))
    issues = geometry_pipeline.spec_accuracy_issues(
        RIGHT_TRIANGLE_QUESTION, spec, assess_spec(spec)
    )
    assert issues == []


def test_wrong_length_is_rejected():
    spec = normalize_spec(build_spec_from_question(RIGHT_TRIANGLE_QUESTION))
    bad = dict(spec)
    bad["points"] = {**spec["points"], "B": (5.0, 0.0)}
    issues = geometry_pipeline.spec_accuracy_issues(
        RIGHT_TRIANGLE_QUESTION, bad, assess_spec(bad)
    )
    assert any("AB" in issue for issue in issues)


def test_unknown_constraint_type_is_rejected():
    spec = normalize_spec(build_spec_from_question(RIGHT_TRIANGLE_QUESTION))
    bad = dict(spec)
    bad["constraints"] = [*spec["constraints"], {"type": "mystery"}]
    issues = geometry_pipeline.spec_accuracy_issues(
        RIGHT_TRIANGLE_QUESTION, bad, assess_spec(bad)
    )
    assert any("không được hỗ trợ" in issue for issue in issues)


def test_plane_geometry_detector_skips_number_problems():
    assert geometry_pipeline.is_plane_geometry_problem(RIGHT_TRIANGLE_QUESTION)
    assert geometry_pipeline.is_plane_geometry_problem(
        "Cho hình chữ nhật ABCD có AB = 8cm, BC = 6cm. Tính đường chéo AC."
    )
    for question in (
        "Giải phương trình 2x^2 - 5x + 2 = 0",
        "Tính diện tích hình phẳng giới hạn bởi parabol y = x^2 và y = 2x",
        "Cho góc α thỏa mãn sin α = 1/2. Tính cos α.",
        "Cho hình lập phương ABCD.A'B'C'D' cạnh a. Tính thể tích.",
    ):
        assert not geometry_pipeline.is_plane_geometry_problem(question)


def test_llm_path_rejects_unverified_figure(monkeypatch):
    calls = {"count": 0}

    def fake_generate(*_args, **_kwargs):
        calls["count"] += 1
        return _FakeResult(_bad_median_spec())

    monkeypatch.setattr(geometry_pipeline.router, "generate", fake_generate)
    with pytest.raises(GeometrySpecError) as excinfo:
        geometry_pipeline.create_figure(TRIANGLE_MEDIAN_QUESTION, "", output_path=None)
    assert calls["count"] == 3
    assert "AB" in str(excinfo.value)


def test_llm_path_repairs_until_verified(monkeypatch):
    responses = [_bad_median_spec(), _good_median_spec()]
    calls = {"count": 0}

    def fake_generate(*_args, **_kwargs):
        text = responses[min(calls["count"], len(responses) - 1)]
        calls["count"] += 1
        return _FakeResult(text)

    monkeypatch.setattr(geometry_pipeline.router, "generate", fake_generate)
    result = geometry_pipeline.create_figure(
        TRIANGLE_MEDIAN_QUESTION, "", output_path=None
    )
    assert result["verified"] is True
    assert result["issues"] == []
    assert calls["count"] == 2


def test_backend_serves_same_figure_dir_as_pipeline():
    from app.core import config as backend_config

    assert backend_config.FIGURE_DIR.resolve() == geometry_pipeline.FIGURE_DIR.resolve()


def test_figure_endpoint_handles_geometry_and_non_geometry():
    from app.api import math as math_api
    from app.schemas.math import FigureRequest

    non_geo = math_api.create_figure(
        FigureRequest(question="Giải phương trình 2x^2 - 5x + 2 = 0")
    )
    assert non_geo["is_geometry"] is False

    geo = math_api.create_figure(FigureRequest(question=RIGHT_TRIANGLE_QUESTION))
    assert geo["is_geometry"] is True
    assert geo["verified"] is True
    assert geo["image_url"].startswith("/figures/")
    filename = geo["image_url"].rsplit("/", 1)[-1]
    assert (geometry_pipeline.FIGURE_DIR / filename).is_file()
