# Kiến trúc Geometry Engine — MathMind-AI V2

## 1. Tổng quan kiến trúc

Geometry Engine được tổ chức thành package `ai_engine/geometry/` gồm 4 lớp độc lập, giao tiếp qua các dataclass chuẩn hóa trong `schemas.py`:

```text
ai_engine/geometry/
├── __init__.py          # Public API: parse, solve, verify, parse_asy
├── schemas.py           # GeometryProblem, GeometrySolution, GeometryVerificationResult, DiagramData
├── asy_parser.py        # Safe static parser cho khối [asy]...[/asy]
├── parser.py            # Vietnamese Geometry Parser + hợp nhất dữ kiện từ Asy
├── verifier.py          # Geometry Verifier (5 trạng thái + đối chiếu độc lập)
└── solvers/
    ├── __init__.py      # GeometrySolver facade
    ├── base.py          # Rule engine base, budget (max_steps, timeout_s), cycle detection
    ├── triangle.py      # Tam giác (Pythagoras, Heron, góc, cân, đều, đồng dạng, đường phụ)
    ├── quadrilateral.py # Tứ giác (vuông, chữ nhật, bình hành, thoi, thang)
    ├── circle.py        # Đường tròn (C, S, dây cung, góc ở tâm/nội tiếp, cung, tiếp tuyến)
    ├── polygon.py       # Đa giác (tổng góc trong/ngoài, đa giác đều, phân chia tam giác)
    ├── coordinate.py    # Hình học tọa độ (khoảng cách, trung điểm, đường thẳng, Shoelace, đường tròn)
    ├── solid.py         # Hình học không gian (lập phương, hộp, lăng trụ, chóp, trụ, nón, cầu)
    └── multistep.py     # Bộ suy luận nhiều bước (forward-chaining có giới hạn bước & thời gian)
```

## 2. Luồng dữ liệu & Tích hợp LangGraph

```text
User Question (+ optional [asy] block)
      │
      ▼
[prepare] ──► question_type == "geometry"?
      │
      ├── No  ──► Existing Math Tools (combinatorics, number_theory, calculus, solver_first)
      │
      └── Yes ──► [math_tools]
                    ├── GeometryParser.parse(question) ──► GeometryProblem
                    ├── GeometrySolver.solve(problem)  ──► GeometrySolution
                    └── GeometryVerifier.verify(problem, solution) ──► VerificationResult
                          │
                          ├── VERIFIED ──► tool_result (certain=True) ──► Qwen3-4B (trình bày lời giải)
                          └── UNSUPPORTED / INSUFFICIENT_DATA / UNVERIFIED ──► Qwen3-4B tự giải
                                │
                                ▼
                          [verify] ──► GeometryVerifier đối chiếu độc lập đáp án Qwen3-4B vs Solver
```

## 3. Giao diện chuẩn (Interfaces)

- `GeometryParser.parse(problem: str, asy_code: str | None = None) -> GeometryProblem`
- `GeometrySolver.solve(problem: GeometryProblem, *, max_steps: int = 20, timeout_s: float = 2.0) -> GeometrySolution`
- `GeometryVerifier.verify(problem: GeometryProblem, solution: GeometrySolution | None = None, *, llm_answer: str | None = None, llm_final_answer: str | None = None) -> GeometryVerificationResult`

## 4. Quy ước trạng thái

- **Parser**: `parsed`, `insufficient_data`, `contradictory`, `unsupported`
- **Solver**: `solved`, `insufficient_data`, `contradictory`, `unsupported`, `timeout`
- **Verifier**: `VERIFIED`, `FAILED`, `UNVERIFIED`, `INSUFFICIENT_DATA`, `UNSUPPORTED`
