# STEP SOLVER REPORT — MathMind-AI V2 (giải từng bước)

> Thời điểm: 2026-12-05
> Mục tiêu: giải toán từng bước (StepCard + gia sư AI theo bước) trên giao diện
> 2 cột desktop / 1 cột mobile, đồng thời giữ các sửa lỗi AI Tutor/scope guard trước đó.

## 1. Mục tiêu & thiết kế

- Hoàn thành **tất cả 8 nhóm bài** trong `benchmark_500.csv`:
  algebra, prealgebra, calculus, geometry, probability, number_theory,
  precalculus_graph, advanced_multistep.
- Bước giải: SymPy/template tất định trước, fallback tách từ lời giải model;
  gắn nhãn nguồn (`sympy` / `model` / `mixed`); **không bịa bước/số**.
- Tutor theo bước dùng endpoint riêng `/api/math/step-tutor` (local-only, không RAG,
  không cloud).
- UI 2 cột desktop (chat trái + panel giải từng bước phải), 1 cột mobile (panel
  hiện dưới message có solution); fallback về render `answer` hiện tại nếu không
  có `solution`; a11y; persistence theo JWT `sub` (giữ nguyên solverSession).
- Không retrain/thay/ghi đè/xoá checkpoint, adapter, merged model, GGUF, dataset;
  `local_only` tuyệt đối không gọi cloud.
- Giữ nguyên `/api/math/*`, `/api/ai/*`, auth, DB, JWT, phân quyền, lịch sử,
  tương thích frontend; field `solution` là additive, `answer` không đổi.
- Không fake benchmark/UI-only; điều kiện thiếu đánh dấu BLOCKED; báo số thật theo
  từng nhóm.

## 2. Kiến trúc

```
ai_engine/steps/
├── __init__.py            # xuất build_solution
├── normalize.py           # chuẩn hoá Unicode (², −, ×, ÷, √, ·), tách phương trình,
│                          # fmt LaTeX/plain, hợp đồng solution/step
├── arithmetic.py          # tính biểu thức, phần trăm
├── quadratic.py           # bậc 1/2, hệ PT, bất PT; Δ>0/=/<0, a=1, phân số
├── calculus.py            # đạo hàm, tích phân xác định/vô định, giới hạn
├── number_theory.py       # ƯCLN, BCNN, phân tích, nguyên tố, lũy thừa mod, chia hết, đếm ước
├── geometry.py            # hình tròn, chữ nhật/vuông, tam giác vuông, đa diện, thể tích
├── probability.py         # xúc xắc, đồng xu, bi, bài tay
├── precalculus_graph.py   # khảo sát hàm số, parabol (đỉnh, nghiệm, trục đối xứng, đồ thị)
└── advanced_multistep.py  # cấp số cộng, chia theo tỉ lệ "gấp k lần", năng suất/nhân công
builder.py                 # dispatch builder theo nhóm; fallback tách bước từ model
```

- Mỗi builder chỉ trả lời khi nhận dạng được dạng bài *chắc chắn*; trả `None` nếu
  không chắc để pipeline dùng lời giải model (được tách bước riêng) — tuyệt đối
  không bịa bước hoặc bịa số.
- Hợp đồng `solution`: `topic`, `topic_label`, `title`, `source`
  (`sympy|model|mixed`), `steps[]` (`id`, `order`, `title`, `body`, `math[]`,
  `kind`, `concept`, `hints`), `conclusion`, `graph`.
- `graph` (chỉ precalculus_graph): expression, x_range, y_range, samples,
  points (đỉnh/nghiệm) — render lại bằng `GraphCanvas` (mafs) của Studio.
- Backend: `SolveResponse.solution` (additive, `{}` nếu không có); `step_tutor()`
  trong `ai_engine/guardrails/scope.py` kiểm tra phạm vi trước, sau đó gọi model
  local 1 lượt (`providers=["local"]`), không RAG; endpoint `/api/math/step-tutor`.

## 3. Scope guard tiếng Việt (P0.0 — đã fix BUG-15)

Trước sửa: `problem_vi` chỉ **463/500** (32 needs_clarification, 5 non_math).
Sau sửa: **500/500** cả `problem` (EN) và `problem_vi` (VI); vẫn chặn **11/11**
câu ngoài toán, hỏi lại **8/8** câu thiếu đề; 0 lời gọi LLM cho câu bị chặn.

Tín hiệu mới: số bằng chữ Việt (một…chín trăm, nghìn, triệu, tỷ), từ toán ngữ
đặc thù (ƯCLN, BCNN, cấp số cộng/nhân, tổ hợp/chỉnh hợp/hoán vị, định lý
Pythagoras…), cấu trúc "gấp k lần", "quay x độ", "hướng bắc/nam/đông/tây".

## 4. Backend: gắn `solution` vào `SolveResponse`

- `backend/app/schemas/math.py`: thêm `solution: dict = {}` vào `SolveResponse`;
  thêm `StepTutorRequest` / `StepTutorResponse` schemas.
- `backend/app/core/engine.py`: `_attach_solution()` chạy builder tất định,
  rồi fallback tách bước từ `answer`; gắn vào payload `solve_math` /
  `solve_math_stream` (blocking + stream + stream fallback). Câu bị guard:
  `solution = {}`. Thêm `step_tutor()` (local-only, 1 lượt model local, không
  RAG/không cloud).

## 5. Frontend

`frontend/src/types/solution.ts`: `SolutionStep`, `SolutionGraph`, `SolverSolution`,
`SolverTutorMessage`, `PRACTICE_TOPIC_BY_SOLUTION`, `isValidSolution`.

Components mới (`frontend/src/components/solver/`):
- `MathBlock.tsx` — render các công thức của một bước bằng KaTeX.
- `StepCard.tsx` — một bước (tiêu đề, nội dung, công thức, khái niệm, gợi ý,
  nút "Hỏi gia sư", toggle "Đã hiểu").
- `StepList.tsx` — danh sách bước, highlight bước đang chọn.
- `SolutionHeader.tsx` — chủ đề, nhãn nguồn ("Tính bởi SymPy" / "AI trình bày"
  / "SymPy + AI"), tiêu đề, nút "Làm bài tương tự" + "Vẽ đồ thị".
- `ConclusionCard.tsx` — kết luận (màu xanh cây).
- `SolutionGraph.tsx` — đồ thị dùng lại `GraphCanvas` của Studio.
- `StepTutor.tsx` — khung hỏi gia sư theo bước (câu nhanh + ô nhập; footer
  "AI có thể mắc lỗi. Hãy kiểm tra kết quả.").

`frontend/src/pages/Solver.tsx`: chuyển layout sang 2 cột (chat trái + panel
giải từng bước phải trên desktop; 1 cột mobile, panel hiện dưới message có
solution); `SolverMessage` bổ sung trường `solution`; persistence `solution` theo
`sub` qua `solverSession.ts`; fallback render `answer` nếu không có `solution`.

`frontend/src/lib/solverSession.ts`: thêm trường `solution` vào `SolverMessage`
và `stripUiFields`.

## 6. Kết quả kiểm thử

| Kiểm thử | Kết quả |
|---|---|
| `tests/test_v2_solution_steps.py` (builder unit) | **24/24 PASS** |
| `tests/test_v2_solution_steps_groups.py` (8 nhóm) | **13/13 PASS** |
| Toàn bộ backend `pytest tests/` | **380/380 PASS** (+37 test mới) |
| Frontend Vitest | **56/56 PASS** |
| `npm run build` | **SUCCESS** |

### 6.1 Demo đề mục tiêu: `2x² − 5x + 2 = 0`

Builder đại số (SymPy) nhận dạng phương trình bậc hai:

- Δ = (−5)² − 4·2·2 = 25 − 16 = **9** (> 0 → hai nghiệm phân biệt).
- x₁ = (5 + 3) / 4 = **2**; x₂ = (5 − 3) / 4 = **1/2**.
- Kết luận: "Vậy x = 1/2 hoặc x = 2."
- `source = "sympy"`, 5 bước, `conclusion` chứa `1/2` và `2`.

Các mẫu builder khác đã kiểm thử qua test:
- `3x + 6 = 0` → x = −2 (bậc nhất).
- `2x + y = 5; x − y = 1` → (2; 1) (hệ, quy tắc Cramer).
- `2x − 3 > 5` → x > 4 (bất phương trình).
- `Tích phân của x^2 từ 0 đến 2` → 8/3.
- `Tính diện tích hình tròn bán kính 3` → 9π (giữ ký hiệu π).
- `Cho tam giác ABC vuông tại A, AB = 3, AC = 4. Tính BC` → BC = 5.
- `Gieo một con xúc xắc. Xác suất được mặt chẵn là bao nhiêu?` → 1/2.
- `Term thứ 100 của dãy số cấp số cộng 6, 10, 14, 18, …` → 402.
- `Khảo sát hàm số y = x^2 − 4x + 3` → đỉnh I(2; −1), có `graph`.

## 7. RAG policy

- Tắt RAG cho **sinh bước** và **tutor** (P0–P2): recall thấp (Recall@8 0.26,
  MRR 0.25), nguy cơ copy số/neo đáp án, token/latency; từng có BUG-01 vượt
  context. Luồng `/solve` vẫn bật RAG mặc định.
- "Làm bài tương tự" dùng `/api/practice/generate`; topic không hỗ trợ thì disable
  + tooltip, không fake.
- Ngoại lệ RAG có điều kiện chỉ khi fallback dạng lạ và câu hỏi khái niệm
  (top_k 2–3, score ≥ 0.6, ẩn đáp án tham khảo) — A/B ở P3.

## 8. Giới hạn / chưa làm (P1–P3)

- P1: calculus/number_theory/combinatorics builder chi tiết hơn.
- P2: geometry/precalculus_graph/advanced_multistep mở rộng.
- P3: tutor persistence (lưu lời tutor theo `sub`), graph tương tác đầy đủ,
  RAG A/B cho bước.
- Accuracy direct-answer (26.2%) đo với prompt trước khi thêm quy tắc 11–13;
  scope guard không can thiệp câu toán, nên báo cáo **không claim lại** accuracy
  cho prompt mới.
