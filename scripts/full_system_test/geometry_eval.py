"""Geometry and graphing checks.

Part A (deterministic): hand-written geometry specs go through the real
parse -> normalize -> constraint-solve -> assess -> render pipeline.  This
validates figure generation without depending on the LLM.

Part B: the geometry verifier computes expected values for common plane
geometry word problems; compare with independent references.

Part C (optional, --with-llm): two end-to-end ``create_figure`` calls where the
local model must emit the JSON spec.  Slow on CPU, so it is opt-in.

Usage:
  python geometry_eval.py
  python geometry_eval.py --with-llm
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
os.environ.setdefault("AI_MODE", "local_only")
os.environ.setdefault("GEOMETRY_ENABLED", "1")
# Smaller spec budget keeps the CPU-only end-to-end check practical.
os.environ.setdefault("GEOMETRY_MAX_SPEC_TOKENS", "700")

import sympy as sp  # noqa: E402

from geometry import (  # noqa: E402
    assess_spec,
    normalize_spec,
    parse_spec,
    render_geometry,
    solve_constraints,
    spec_to_dict,
)
from geometry_verify import expected_value  # noqa: E402

DATA = ROOT / "reports/full_system_test/data"
FIG_DIR = DATA / "geometry_figures"
OUT = DATA / "geometry_results.json"

SPECS = {
    "triangle_3_4_5": {
        "title": "Tam giac ABC vuong tai A",
        "points": {"A": [0, 0], "B": [4, 0], "C": [0, 3]},
        "segments": [["A", "B"], ["B", "C"], ["C", "A"]],
        "constraints": [
            {"type": "distance", "a": "A", "b": "B", "value": 4},
            {"type": "distance", "a": "A", "b": "C", "value": 3},
            {"type": "distance", "a": "B", "b": "C", "value": 5},
            {"type": "angle", "vertex": "A", "arms": ["AB", "AC"], "value": 90},
        ],
    },
    "rectangle_5_3": {
        "title": "Hinh chu nhat ABCD",
        "points": {"A": [0, 0], "B": [5, 0], "C": [5, 3], "D": [0, 3]},
        "polygons": [["A", "B", "C", "D"]],
        "segments": [["A", "B"], ["B", "C"], ["C", "D"], ["D", "A"]],
        "constraints": [
            {"type": "distance", "a": "A", "b": "B", "value": 5},
            {"type": "distance", "a": "B", "b": "C", "value": 3},
            {"type": "perpendicular",
             "segments": [["A", "B"], ["B", "C"]]},
            {"type": "parallel", "segments": [["A", "B"], ["D", "C"]]},
        ],
    },
    "circle_radius_3": {
        "title": "Duong tron tam O ban kinh 3",
        "points": {"O": [0, 0], "A": [3, 0], "B": [0, 3]},
        "segments": [["O", "A"], ["O", "B"]],
        "circles": [{"center": "O", "radius": 3}],
        "constraints": [
            {"type": "on_circle", "point": "A", "center": "O", "radius": 3},
            {"type": "on_circle", "point": "B", "center": "O", "radius": 3},
        ],
    },
    "midpoint_ab": {
        "title": "Trung diem M cua AB",
        "points": {"A": [0, 0], "B": [4, 0], "M": [1.9, 0.2]},
        "segments": [["A", "B"], ["A", "M"], ["M", "B"]],
        "constraints": [
            {"type": "distance", "a": "A", "b": "B", "value": 4},
            {"type": "midpoint", "point": "M", "of": ["A", "B"]},
        ],
    },
}

VERIFY_CASES = [
    ("Cho tam giác vuông tại A có AB=3, AC=4. Tính BC.", "5"),
    ("Cho hình chữ nhật ABCD có AB=5, BC=3. Tính diện tích.", "15"),
    ("Cho hình vuông ABCD có cạnh 4. Tính chu vi.", "16"),
    ("Tính khoảng cách giữa A(0,0) và B(3,4).", "5"),
    ("Tổng các góc trong của ngũ giác là bao nhiêu độ?", "540"),
    ("Cho đường tròn tâm O bán kính 5. Tính chu vi.", "10*pi"),
]

# Canonical phrasings that the conservative verifier explicitly supports.
VERIFY_CANONICAL = [
    ("Cho hình chữ nhật có chiều dài 5, chiều rộng 3. Tính diện tích hình chữ nhật.", "15"),
    ("Cho hình vuông cạnh 4. Tính chu vi hình vuông.", "16"),
    ("Cho đường tròn bán kính 5. Tính chu vi đường tròn.", "10*pi"),
    ("Tính độ dài AB, biết A(0,0) và B(3,4).", "5"),
]

LLM_CASES = [
    "Cho tam giác ABC có AB=4, AC=3, BC=5. Vẽ hình tam giác ABC.",
    "Cho hình chữ nhật ABCD có AB=5, BC=3. Vẽ hình chữ nhật ABCD.",
]


def is_png(path: Path) -> dict:
    try:
        data = path.read_bytes()[:8]
        return {"exists": path.exists(), "bytes": path.stat().st_size,
                "png": data.startswith(b"\x89PNG\r\n\x1a\n")}
    except Exception as exc:  # noqa: BLE001
        return {"exists": False, "bytes": 0, "png": False,
                "error": f"{type(exc).__name__}: {exc}"}


def deterministic_figures() -> list[dict]:
    FIG_DIR.mkdir(parents=True, exist_ok=True)
    rows = []
    for name, raw in SPECS.items():
        started = time.perf_counter()
        row = {"name": name, "error": ""}
        try:
            spec = normalize_spec(parse_spec(json.dumps(raw)))
            spec = solve_constraints(spec)
            assessment = assess_spec(spec)
            path = FIG_DIR / f"{name}.png"
            render_geometry(spec, path, title=spec.get("title"))
            row.update({
                "valid": bool(assessment.get("valid")),
                "max_residual": assessment.get("max_residual"),
                "issues": assessment.get("issues", []),
                "points": len(spec.get("points", {})),
                "segments": len(spec.get("segments", [])),
                "circles": len(spec.get("circles", [])),
                "constraints": len(spec.get("constraints", [])),
                "file": is_png(path),
                "spec": spec_to_dict(spec),
            })
        except Exception as exc:  # noqa: BLE001
            row["error"] = f"{type(exc).__name__}: {exc}"
        row["latency_ms"] = round((time.perf_counter() - started) * 1000, 1)
        rows.append(row)
    return rows


def verifier_checks(cases=VERIFY_CASES) -> list[dict]:
    rows = []
    for question, expected in cases:
        try:
            result = expected_value(question)
            actual = getattr(result, "value", None)
            kind = getattr(result, "kind", None)
            ok = bool(actual is not None
                      and sp.simplify(sp.sympify(actual) - sp.sympify(expected)) == 0)
            rows.append({
                "question": question,
                "kind": kind,
                "expected": expected,
                "actual": str(actual),
                "correct": ok,
                "detail": getattr(result, "detail", ""),
            })
        except Exception as exc:  # noqa: BLE001
            rows.append({"question": question, "expected": expected,
                         "actual": "", "correct": False,
                         "error": f"{type(exc).__name__}: {exc}"})
    return rows


def llm_figures() -> list[dict]:
    from geometry_pipeline import create_figure

    FIG_DIR.mkdir(parents=True, exist_ok=True)
    rows = []
    for index, question in enumerate(LLM_CASES, 1):
        started = time.perf_counter()
        row = {"question": question}
        try:
            result = create_figure(question, "", output_path=FIG_DIR / f"llm_{index}.png",
                                   providers=["local"], use_cache=False)
            path = Path(result["path"])
            row.update({
                "provider": result.get("provider"),
                "model": result.get("model"),
                "valid": bool(result.get("assessment", {}).get("valid")),
                "max_residual": result.get("assessment", {}).get("max_residual"),
                "points": len(result.get("spec", {}).get("points", {})),
                "file": is_png(path),
            })
        except Exception as exc:  # noqa: BLE001
            row["error"] = f"{type(exc).__name__}: {exc}"
        row["latency_s"] = round(time.perf_counter() - started, 1)
        rows.append(row)
    return rows


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--with-llm", action="store_true")
    args = parser.parse_args()

    deterministic = deterministic_figures()
    verifier = verifier_checks()
    verifier_canonical = verifier_checks(VERIFY_CANONICAL)
    llm = llm_figures() if args.with_llm else []
    summary = {
        "deterministic": {
            "cases": len(deterministic),
            "rendered": sum(1 for r in deterministic
                            if r.get("file", {}).get("png")),
            "valid": sum(1 for r in deterministic if r.get("valid")),
            "rows": deterministic,
        },
        "verifier": {
            "cases": len(verifier),
            "correct": sum(1 for r in verifier if r["correct"]),
            "rows": verifier,
            "note": "Natural paraphrases; the verifier is intentionally conservative.",
        },
        "verifier_canonical": {
            "cases": len(verifier_canonical),
            "correct": sum(1 for r in verifier_canonical if r["correct"]),
            "rows": verifier_canonical,
        },
        "llm_end_to_end": {
            "cases": len(llm),
            "rendered": sum(1 for r in llm if r.get("file", {}).get("png")),
            "rows": llm,
        },
        "graphing": {
            "note": "Function graphing is handled by the deterministic graph math "
                    "tool (samples + critical points), evaluated in "
                    "math_tools_eval.py; the V2 pipeline does not render function "
                    "plots server-side.",
        },
    }
    OUT.write_text(json.dumps(summary, indent=2, ensure_ascii=False, default=str),
                   encoding="utf-8")
    print(json.dumps({
        "deterministic": summary["deterministic"]["rendered"],
        "valid": summary["deterministic"]["valid"],
        "verifier": summary["verifier"]["correct"],
        "verifier_cases": summary["verifier"]["cases"],
        "verifier_canonical": summary["verifier_canonical"]["correct"],
        "verifier_canonical_cases": summary["verifier_canonical"]["cases"],
        "llm": summary["llm_end_to_end"],
    }, indent=2, ensure_ascii=True, default=str), flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
