#!/usr/bin/env python
# -*- coding: utf-8 -*-
import os
print = lambda *a, **k: None  # suppress output

import sys
sys.stdout.reconfigure(encoding='utf-8')

import os
os.environ["MATH_CONSTRAINTS_SELF_CORRECT_ATTEMPTS"] = "1"

from math_constraints.geometry_theorem import (
    check_theorem_applies, get_theorem, list_theorems, suggest_theorems
)
from math_constraints.geometry_planner import ProofPlanner, ProofStep
from math_constraints.geometry_obligation import ObligationTracker

print("=" * 60)
print("1. LIST THEOREMS")
print("=" * 60)
theorems = list_theorems()
for t in theorems:
    # Encode safely
    name = t.name.encode('ascii', 'replace').decode('ascii')
    conds = str(t.conditions)
    print(f"  {t.id}: {name} - conditions: {conds}")

print()
print("=" * 60)
print("2. CHECK THEOREM APPLIES")
print("=" * 60)
applies, missing = check_theorem_applies("PYTHAGORAS", ["tam giác ABC", "góc B vuông"])
print(f"PYTHAGORAS applies={applies}, missing={missing}")

applies, missing = check_theorem_applies("THALES", ["c直线 song song cắt hai cạnh tam giác"])
print(f"THALES applies={applies}, missing={missing}")

applies, missing = check_theorem_applies("TRIANGLE_ANGLE_SUM", ["tam giác ABC"])
print(f"TRIANGLE_ANGLE_SUM applies={applies}, missing={missing}")

print()
print("=" * 60)
print("3. SUGGEST THEOREMS")
print("=" * 60)
givens = ["tam giác ABC", "góc A = 60°, góc B = 60°"]
goal = "tính cạnh BC"
suggested = suggest_theorems(givens, goal)
print(f"Given: {givens}, Goal: {goal}")
print(f"Suggested theorems: {suggested}")

print()
print("=" * 60)
print("4. PROOF PLANNER")
print("=" * 60)
planner = ProofPlanner()
givens = ["tam giác vuông ABC", "góc A vuông"]
goal = "tính cạnh huyền BC"
steps = planner.plan_proof(givens, goal)
print(f"Givens: {givens}, Goal: {goal}")
for s in steps:
    print(f"  Step {s.step}: {s.action} - {s.description[:50] if s.description else ''}")
    if s.theorem_id:
        th = get_theorem(s.theorem_id)
        if th:
            print(f"    Theorem: {s.theorem_id}, Conclusion: {th.conclusion[:30] if th.conclusion else ''}")

summary = planner.plan_summary(steps)
print(f"Summary: {summary}")

print()
print("=" * 60)
print("5. OBLIGATION TRACKER")
print("=" * 60)
tracker = ObligationTracker("chứng minh AB = CD", ["A là trung điểm BD"])
print(f"Initial status: {tracker.status()}")
print(f"Remaining: {len(tracker.remaining())} obligations")

tracker.prove("OBL-1", "dùng định lý giữa")
print(f"After prove OBL-1: status={tracker.status()}")
print(f"Remaining: {len(tracker.remaining())} obligations")

tracker2 = ObligationTracker("chứng minh góc A bằng 90°", [])
tracker2.block("OBL-1", "thiếu dữ kiện góc")
print(f"After block: status={tracker2.status()}")
report = tracker2.report()
print(f"Report overall: {report.overall_status.value}")

from math_constraints.consistency import check_solution_consistency

print()
print("=" * 60)
print("6. TEST CONSISTENCY (P1)")
print("=" * 60)
r = check_solution_consistency(
    "x^2 = 4",
    "x^2 = 4\nx = 2, x = -2",
    r"\boxed{2; -2}"
)
print(f"Matching case: {r.overall_status.value} - {[(x.rule_id, x.status.value) for x in r.results]}")

r2 = check_solution_consistency(
    "x^2 = 4",
    "x^2 = 4\nx = 2",
    r"\boxed{2; -2}"
)
print(f"Mismatch case: {r2.overall_status.value} - {[(x.rule_id, x.status.value) for x in r2.results]}")

print()
print("ALL TESTS DONE")
