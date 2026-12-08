"""Kiểm tra dữ liệu mở rộng của lời giải bậc hai (đồ thị, tô đỏ, nhẩm nghiệm)."""

from __future__ import annotations

from ai_engine.steps.quadratic import build


def test_quadratic_has_parabola_graph_and_roots() -> None:
    solution = build("2x^2 - 5x + 2 = 0")
    assert solution is not None

    graph = solution["graph"]
    assert graph is not None
    assert graph["expression"]
    assert len(graph["samples"]) > 50
    labels = [point["label"] for point in graph["points"]]
    assert "Đỉnh" in labels
    assert labels.count("Nghiệm") == 2
    roots = sorted(
        point["x"] for point in graph["points"] if point["label"] == "Nghiệm"
    )
    assert roots == [0.5, 2.0]


def test_quadratic_emphasis_marks_negative_coefficient() -> None:
    solution = build("2x^2 - 5x + 2 = 0")
    assert solution is not None
    delta_step = next(step for step in solution["steps"] if step["order"] == 2)
    assert delta_step["emphasis"] == ["(-5)^2"]
    assert "(-5)^2" in delta_step["math"][0]


def test_quadratic_without_negative_b_has_no_emphasis() -> None:
    solution = build("x^2 + 3x + 2 = 0")
    assert solution is not None
    delta_step = next(step for step in solution["steps"] if step["order"] == 2)
    assert delta_step["emphasis"] == []


def test_shortcuts_detect_root_one() -> None:
    solution = build("x^2 - 3x + 2 = 0")
    assert solution is not None
    shortcuts = " ".join(solution["shortcuts"])
    assert "nghiệm $x = 1$" in shortcuts
    assert "Viète" in shortcuts


def test_shortcuts_report_no_real_root() -> None:
    solution = build("x^2 + x + 1 = 0")
    assert solution is not None
    shortcuts = " ".join(solution["shortcuts"])
    assert "không có nghiệm thực" in shortcuts
    graph = solution["graph"]
    assert graph is not None
    assert all(point["label"] != "Nghiệm" for point in graph["points"])


def test_double_root_keeps_single_marked_point() -> None:
    solution = build("x^2 - 2x + 1 = 0")
    assert solution is not None
    graph = solution["graph"]
    assert graph is not None
    xs = [point["x"] for point in graph["points"]]
    assert len(xs) == 1
    assert abs(xs[0] - 1.0) < 1e-9
