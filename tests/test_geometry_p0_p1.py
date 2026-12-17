"""Test P0/P1 hình học: Theorem Engine, Proof Planner, Obligation Tracking."""

from __future__ import annotations

import pytest

from math_constraints.geometry_obligation import ObligationTracker
from math_constraints.geometry_planner import ProofPlanner
from math_constraints.geometry_theorem import (
    check_theorem_applies,
    get_theorem,
    suggest_theorems,
)


def test_get_known_theorem():
    theorem = get_theorem("PYTHAGORAS")
    assert theorem is not None
    assert theorem.id == "PYTHAGORAS"
    assert "tam giác vuông" in theorem.conditions


def test_suggest_theorems_from_givens():
    ids = suggest_theorems(["tam giác vuông ABC", "góc A vuông"], "tính BC")
    assert "PYTHAGORAS" in ids


def test_theorem_applies_and_missing():
    applies, missing = check_theorem_applies("PYTHAGORAS", ["tam giác vuông ABC"])
    assert applies is True
    assert missing == []

    applies, missing = check_theorem_applies("TANGENT_RADIUS", ["tam giác ABC"])
    assert applies is False
    assert missing


def test_planner_produces_steps():
    planner = ProofPlanner()
    steps = planner.plan_proof(["tam giác ABC"], "tính góc A + góc B + góc C")
    assert len(steps) >= 1
    summary = planner.plan_summary(steps)
    assert "num_steps" in summary
    assert "theorems_used" in summary


def test_obligation_tracker_lifecycle():
    tracker = ObligationTracker("chứng minh AB = CD", ["A là trung điểm BC"])
    assert tracker.status() == "incomplete"
    assert len(tracker.remaining()) >= 1

    tracker.prove("OBL-1", "dùng định lý giữa")
    assert tracker.status() == "complete"
    assert tracker.report().overall_status is not None

    # Obligation không tồn tại -> không làm gì.
    assert tracker.prove("OBL-999", "") is False


def test_obligation_blocked():
    tracker = ObligationTracker("chứng minh X", [])
    tracker.block("OBL-1", "thiếu dữ kiện")
    assert tracker.status() == "blocked"
    assert any(r.status.value == "FAIL" for r in tracker.report().results)
