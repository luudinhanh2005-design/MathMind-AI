# Solver Precision Report (TASK 03)

## Thay đổi
- `ai_engine/geometry/solvers/multistep.py`: thêm gate eligibility (`_is_solver_eligible`) và target-match (`_solution_matches_target`) trước khi nhận kết quả SOLVED.
- Solver chỉ trả SOLVED khi: target rõ, solver phù hợp, và method khớp loại target/object.
- `ai_engine/geometry/verifier.py`: thêm guard `target_match` (không verify/không accept khi method không khớp requested target).
- `ai_engine/orchestration/nodes.py` và `rag_pipeline.py`: chỉ promote geometry answer khi `SOLVED + VERIFIED + target extraction eligible/confident`.

## Rule routing / guard thêm
- `area` không chấp nhận `circle_area` khi target object là polygon/triangle/quadrilateral/shaded region/inscribed triangle.
- `volume` không chấp nhận nhầm object (`cube_volume` cho pyramid/cylinder/cone/sphere...).
- `coordinate/intersection` không chấp nhận method area/length/angle.
- `angle` (góc cần tìm) không chấp nhận `angle_sum` đa giác; riêng `triangle_angle_sum` được chấp nhận vì là tìm góc còn lại.
- `length` chấp nhận pythagorean/segment/height/radius/diameter/distance/chord/... nhưng loại perimeter/area/volume/angle_sum.

## Kết quả deterministic trên 100 câu geometry (no LLM)

Nguồn: `reports/geometry_precision/solver_deterministic_audit.csv`

- Solver solved: **3/100**
- Solver verified: **3/100**
- Wrong solved (false positive): **0/3**
- Precision (solved đúng / solved): **100%**

Các case solved đúng:
- 3162: `coordinate_shoelace_area` -> `9` (ref `9`)
- 3234: `coordinate_shoelace_area` -> `12` (ref `12`)
- 3276: `polygon_interior_angle_sum` -> `720 độ` (ref `720`)

## So với TASK 02
- TASK 02 (audit cũ): 11/100 solved, trong đó 8/11 false positive.
- TASK 03: 3/100 solved, 0/3 false positive.
- Đánh đổi: giảm recall solver nhưng loại bỏ hoàn toàn false-positive activation trên bộ case đã biết.

## Rủi ro còn lại
- Recall thấp (nhiều bài hình học khó không có solver deterministic phù hợp).
- Một số câu có target đúng nhưng thiếu dữ kiện cấu trúc/diagram nên phải abstain.
- Benchmark end-to-end cần rerun để xác nhận không có regression do LLM sampling.
