"""Enrich the verified 69-row UNSUPPORTED taxonomy for TASK 07.2 Phase 4."""
from __future__ import annotations

from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "reports" / "geometry_task07" / "08_unsupported_taxonomy.csv"
OUT = ROOT / "reports" / "geometry_task07" / "geometry_unsupported_analysis.csv"

FORMULA = {
    "Triangle": "YES",
    "Polygon": "YES",
    "Solid": "PARTIAL",
    "Circle": "PARTIAL",
    "Quadrilateral": "PARTIAL",
    "Coordinate": "PARTIAL",
}
RISK = {
    "Triangle": "LOW",
    "Polygon": "MEDIUM",
    "Solid": "MEDIUM",
    "Circle": "HIGH",
    "Quadrilateral": "HIGH",
    "Coordinate": "MEDIUM",
}
CAPABILITY = {
    "Triangle": "triangle cevian/altitude/inradius subtype",
    "Polygon": "orthogonal/equiangular polygon composite subtype",
    "Solid": "frustum/composite solid formula",
    "Circle": "circle packing/segment relation",
    "Quadrilateral": "shaded/folded quadrilateral relation",
    "Coordinate": "coordinate geometry subtype",
}
ACTION = {
    "Triangle": "defer_future_triangle",
    "Polygon": "defer_future_polygon",
    "Solid": "defer_low_gain",
    "Circle": "defer_diagram_dependent",
    "Quadrilateral": "defer_diagram_dependent",
    "Coordinate": "defer_low_volume",
}


def main() -> None:
    df = pd.read_csv(SRC)
    out = df.copy()
    out["missing_capability"] = out["primary_category"].map(CAPABILITY)
    out["can_formula"] = out["primary_category"].map(FORMULA)
    out["sympy_verifiable"] = "YES"
    out["false_positive_risk"] = out["primary_category"].map(RISK)
    out["recommended_action"] = out["primary_category"].map(ACTION)
    out["priority"] = 4

    target = out["failure_type"] == "target_extraction"
    out.loc[target, "missing_capability"] = "target relation extraction"
    out.loc[target, "can_formula"] = "NO"
    out.loc[target, "sympy_verifiable"] = "NO"
    out.loc[target, "false_positive_risk"] = "MEDIUM"
    out.loc[target, "recommended_action"] = "fix_target_extractor"
    out.loc[target, "priority"] = 3

    cand_a = out["expansion_candidate"] == "CANDIDATE_A_TRIANGLE_CEVIAN"
    cand_b = out["expansion_candidate"] == "CANDIDATE_B_POLYGON_COMPOSITE"
    out.loc[cand_a, "recommended_action"] = "expand_candidate_A"
    out.loc[cand_a, "priority"] = 1
    out.loc[cand_b, "recommended_action"] = "expand_candidate_B"
    out.loc[cand_b, "priority"] = 2

    # Keep a stable, auditable order.
    out = out.sort_values(["priority", "question_id"])
    out.to_csv(OUT, index=False, encoding="utf-8")
    print(f"wrote {OUT} rows={len(out)}")
    print("recommended_action", out["recommended_action"].value_counts().to_dict())
    print("priority", out["priority"].value_counts().sort_index().to_dict())
    print("can_formula", out["can_formula"].value_counts().to_dict())
    print("sympy_verifiable", out["sympy_verifiable"].value_counts().to_dict())
    print("false_positive_risk", out["false_positive_risk"].value_counts().to_dict())


if __name__ == "__main__":
    main()
