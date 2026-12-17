# Lớp ràng buộc toán học (`math_constraints`)

Tài liệu mô tả lớp kiểm tra deterministic được thêm vào MathMind-AI để giảm
đáp án sai mà **không** sửa đáp án, **không** thêm token và **không** phụ thuộc
mô hình.

## 1. Mục tiêu

- Bắt các đáp án vi phạm điều kiện toán học chắc chắn (miền xác định, miền giá
  trị, dấu, hệ thức hình học, toạ độ, …).
- Ưu tiên bỏ qua (UNKNOWN) hơn là chấm oan: chỉ `FAIL` khi chắc chắn.
- Không đổi đáp án, không đổi prompt sản xuất, không gọi thêm LLM.
- Mục tiêu độ trễ < 20ms/đề, 0 token thêm.

## 2. Nguyên tắc

1. Mặc định `UNKNOWN`; `FAIL` chỉ khi có mâu thuẫn toán học rõ ràng.
2. Chỉ kiểm tra **đáp án cuối cùng**, không quét biến trung gian trong lời giải.
3. Bỏ qua kiểm tra giá trị với câu hỏi dạng “tìm m”, “tìm tham số”, “tập
   nghiệm”, “khoảng/đoạn”, “biện luận”.
4. Không viết lại đáp án: vi phạm chỉ đặt `certain=False` / verifier `failed`
   kèm lý do.
5. Không sửa mô hình/GGUF, prompt sản xuất, dataset, đáp án tham chiếu,
   evaluator hay `.env`.

## 3. Kiến trúc

Hai làn chạy song song, độc lập:

| Làn | Vai trò | Có thể `FAIL`? | Ảnh hưởng `certain`? | Bật mặc định |
|---|---|---|---|---|
| **A. Hard guard** | Chặn đáp án vi phạm chắc chắn | Có | Có | Có |
| **B. Advisory** | Ghi cảnh báo (BĐT, giải tích, KKT…) | Không bao giờ | Không | Không |

Ba tầng kiểm tra của làn A:

1. **Pre-solve** (`check_pre_solve`): kiểm tra đề trước khi giải — đề tự mâu
   thuẫn thì chặn sớm.
2. **Roots** (`check_roots`): kiểm tra từng nghiệm của phương trình.
3. **Answer** (`check_answer`): kiểm tra đáp án số/kết luận cuối cùng.

Từ bản nâng cấp 6 pha, làn A có thêm **pipeline gom bước** (`pipeline.py`) chạy
theo thứ tự Pre-solve → `CMP-01` → Roots → Answer → `TRG-01/02`, dừng sớm khi
chắc chắn `FAIL`. Mọi bước nặng chạy trong **sandbox worker** (`sandbox.py`,
subprocess + timeout + complexity gate) để một biểu thức xấu không treo request.
Pipeline mặc định **tắt** (`MATH_CONSTRAINTS_PIPELINE=0`); khi tắt, engine và
verifier giữ nguyên hành vi cũ.

Với hình học, ngoài text còn có **structured**: `validate_geometry_spec` (spec
vẽ hình) và `validate_geometry_solution` (đọc `GeometryProblem` thật, fallback
text). Mỗi `ConstraintResult` có `source` = `structured` / `text` /
`advisory` để đo nguồn.

## 4. Danh mục rule

### 4.1. Đại số — tập xác định & miền giá trị

| Rule | Nội dung |
|---|---|
| DOM-01..04 | Mẫu khác 0, căn bậc chẵn không âm, logarit dương, tan xác định |
| DOM-05..07 | Số dương, xác suất ∈ [0; 1], tỉ số lượng giác ∈ [−1; 1] |
| DOM-08 | Luỹ thừa hữu tỷ với cơ số âm |
| DOM-09 | Chữ số ∈ {0..9}; chữ số hàng đầu khác 0 |
| DOM-10 | Vận tốc ca nô > vận tốc dòng nước (ngược dòng, nồng độ) |
| DOM-11 | Đại lượng đếm/nguyên phải nguyên |
| EXO-01..03 | Nghiệm ngoại lai: thay lại phương trình gốc |
| ANS-00 | Không trích xuất được đáp án cuối |

### 4.2. Biện luận & hệ phương trình

| Rule | Nội dung |
|---|---|
| ALG-03 | `sin x = m`, `cos x = m` với `\|m\| > 1` → vô nghiệm |
| ALG-04 | Hệ 2×2: `D, Dx, Dy` → nghiệm duy nhất / vô nghiệm / vô số nghiệm |
| ALG-05 | Tam thức bậc hai: trái dấu, cùng dấu, nghiệm kép, vô nghiệm thực |
| ALG-01/02 | Điều kiện nghiệm của phương trình bậc hai (P2). Đã đạt ngưỡng GO trên corpus
  | 38 trap + 40 valid (100% catch, 0% false-reject, p95 ≈ 15ms). Khuyến nghị
  | bật `MATH_CONSTRAINTS_P2_ENABLED=1`. |

### 4.3. Làn B — bất đẳng thức, giải tích, tối ưu

| Rule | Nội dung |
|---|---|
| INEQ-01 | Bình phương không âm |
| INEQ-02 | AM-GM: `Σx ≥ n·(Πx)^(1/n)` |
| INEQ-03 | Cauchy–Schwarz |
| INEQ-04 | Trị tuyệt đối không âm |
| CALC-01 | Đơn điệu theo dấu `f'` |
| CALC-02 | Điều kiện cực trị `f'(x₀) = 0`, xét `f''` |
| CALC-03 | Liên tục tại điểm (mẫu khác 0) |
| CALC-04 | Cấp số nhân lùi vô hạn hội tụ khi `\|q\| < 1` |
| OPT-02 | Nghiệm trong hộp `[low, high]` |
| OPT-03 | Nghiệm nguyên / nhị phân |
| OPT-04 | Điều kiện KKT (stationarity + bù chặt) |

`check_advisory` tự chọn rule theo nội dung đề (bình phương/trị tuyệt đối,
AM-GM hai số dương có tích cho trước, cấp số nhân lùi vô hạn). Mọi bất thường
trả `UNKNOWN` với message bắt đầu `"Cảnh báo: "`.

### 4.4. Hình học phẳng

| Rule | Nội dung |
|---|---|
| GEO-01/02 | Tam giác: bất đẳng thức tam giác, góc trong (0°; 180°) |
| GEO-03..07 | Góc, tam giác vuông/cân/đều, đường tròn, tứ giác |
| GEO-08 | Toàn vẹn tham chiếu điểm trong spec vẽ hình |
| GEO-09 | Đường tròn: dây cung ≤ đường kính |
| GEO-10 | Góc lớn hơn ↔ cạnh đối diện lớn hơn |
| GEO-11 | Đường vuông góc ≤ đường xiên |
| GEO-12 | Cận đẳng chu `S ≤ P²/(12√3)` |
| GEO-13 | Pythagoras `a² + b² = c²` |
| GEO-14 | Hệ thức đường cao: `h² = b'c'`, `a·h = b·c` |
| GEO-15 | Định lý cosin |
| GEO-16 | Phương tích `MA·MB = \|MO² − R²\|` |
| GEO-17 | Ceva / Menelaus |
| GEO-18 | Vị trí điểm với đường tròn |
| GEO-19 | Phân loại tứ giác đặc biệt từ tính chất |
| GEO-20 | Góc giữa hai vectơ |
| GEO-21 | Diện tích tam giác khớp công thức Heron |

### 4.5. Hình giải tích & không gian

| Rule | Nội dung |
|---|---|
| OXY-01 | Điểm thuộc đường thẳng (tổng quát hoặc `y = ax + b`) |
| OXY-02 | Điểm thuộc / nằm trong đường tròn |
| OXY-03 | Hai vectơ cùng phương / vuông góc (2D) |
| OXYZ-01 | Điểm thuộc mặt phẳng |
| OXYZ-02 | Điểm thuộc mặt cầu |
| OXYZ-03 | Ba vectơ đồng phẳng |
| OXYZ-04 | Hai vectơ vuông góc (3D) |
| SOLID-01 | Đường thẳng song song / vuông góc mặt phẳng |
| SOLID-02 | Đỉnh thiết diện thuộc mặt phẳng cắt |
| SOLID-03 | Mặt cầu nội/ngoại tiếp hình trụ |

Nguồn dữ liệu:

- **Text**: `coordinate_rules.check_coordinate_givens` chỉ nhận khi đề ghi rõ
  `A(1; 2)`, `d: 2x − y = 0`, `(P): x + y + z − 6 = 0` **và** câu khẳng định
  `A thuộc d` / `d đi qua A`. Câu phủ định (“không thuộc”) bị bỏ qua.
- **Structured**: `geometry_structured._coordinate_results` dùng toạ độ điểm +
  quan hệ `parallel`/`perpendicular`, hỗ trợ cả hướng đường `y = ax + b`.
- **Solid text**: `solid.check_solid_text` chỉ chạy khi đề có “hình trụ” +
  “mặt cầu” + “nội/ngoại tiếp” kèm đủ `r`, `h`, `R`.

### 4.6. Nâng cấp kiểm chứng (6 pha)

| Rule | Nội dung | Module |
|---|---|---|
| EQV-01 | Tương đương biểu thức bằng `simplify/radsimp/cancel/trigsimp` | `equivalence.py` |
| EQV-02 | Numeric spot-check 10 điểm; chỉ PASS khi đủ 10/10, FAIL khi ≥8/8 lệch | `equivalence.py` |
| SET-01 | So tập nghiệm: khoảng/đoạn/hợp/giao/`R \ {0}`/tập hữu hạn | `intervals.py` |
| UNIT-01 | Quy đổi đơn vị cùng chiều về canonical rồi so số | `units.py`, `answer_equivalence.py` |
| UNIT-02 | Cảnh báo đề trộn nhiều đơn vị cùng chiều (advisory) | `units.py` |
| CMP-01 | Phát hiện đáp án **thiếu nghiệm** của phương trình đa thức/hữu tỉ | `completeness.py` |
| TRG-01 | `sin u = k` / `cos u = k` với `\|k\| > 1` là vô nghiệm | `trig_rules.py` |
| TRG-02 | Nhập nhằng độ/radian khi đề không nêu đơn vị → `UNKNOWN` | `trig_rules.py` |
| SBOX-00 | Bước chạy vượt ngân sách/độ phức tạp → `UNKNOWN` | `sandbox.py`, `pipeline.py` |

CMP-01 chỉ chạy khi: đề là **một** phương trình đa thức/hữu tỉ bậc ≤ 4, không
phải hệ/bất phương trình/tham số/chứng minh, đáp án là nghiệm **chính xác**, và
`MATH_CONSTRAINTS_CMP_ENABLED=1`. Nó tôn trọng điều kiện khoảng trong đề
(ví dụ `x > 0 và x^2 = 4` chỉ xét nghiệm dương).

## 5. Điểm tích hợp

| File | Vai trò |
|---|---|
| `verifier.py` | `_apply_constraint_checks` — pipeline mới khi bật, ngược lại `check_answer`; nâng `failed` khi vi phạm |
| `ai_engine/math_tools/engine.py` | Pipeline mới khi bật, ngược lại đặt `certain=False` + `check_roots` |
| `backend/app/core/engine.py` | `warmup_pipeline` gọi `math_constraints.warmup()` (kèm warm worker sandbox khi bật pipeline) |
| `math_constraints/pipeline.py` | `evaluate_answer` gom Pre-solve → CMP → Roots → Answer → Trig, short-circuit FAIL |
| `math_constraints/sandbox.py` | Worker subprocess, timeout, complexity gate, cache LRU, `SBOX-00` khi quá hạn |
| `ai_engine/geometry/verifier.py` | `_run_constraint_checks(problem, solution)` |
| `geometry_pipeline.py` | `validate_geometry_spec` trước khi vẽ |
| `rag_pipeline.py` | Pre-solve gate + đưa `constraint_results` ra API |
| `backend/app/schemas/math.py`, `frontend/src/pages/Solver.tsx` | Hiển thị kết quả ràng buộc |

## 6. Sai số & nghiệm làm tròn

Để tránh chấm oan khi đáp án ghi nghiệm dưới dạng thập phân đã làm tròn (ví dụ `1.4142` thay cho `√2`):

- `decimal_places(value)`: đếm số chữ số thập phân của đáp án.
- `root_tolerance(value)`: sai số cho phép = `0.5 × 10⁻ᵈ` (d = số chữ số thập phân). Nghiệm chính xác (số nguyên, căn, phân số) dùng sai số cực nhỏ `1e-9`.
- `is_approximate_root(value)`: nhận biết số đã làm tròn.
- `split_root_text(text)`: tách danh sách nghiệm, tôn trọng dấu phẩy thập phân kiểu Việt Nam (`1,4142` là **một** nghiệm, không bị tách thành `1` và `4142`).

Quy tắc an toàn: nếu nghiệm là số làm tròn mà lệch → trả `UNKNOWN` (không kết luận sai), **không bao giờ** `FAIL`. Chỉ `FAIL` khi nghiệm chính xác (số nguyên/căn/phân số) nhưng sai thật.

## 7. Cờ môi trường

| Biến | Mặc định | Ý nghĩa |
|---|---|---|
| `MATH_CONSTRAINTS_PIPELINE` | `0` | Bật `pipeline.evaluate_answer` trong engine/verifier. Khi bật, lần đầu nên gọi `math_constraints.warmup()` để khởi động worker sandbox. |
| `MATH_CONSTRAINTS_CMP_ENABLED` | `0` | Bật CMP-01 phát hiện thiếu nghiệm (chỉ phương trình đa thức/hữu tỉ bậc ≤ 4, nghiệm chính xác). |
| `MATH_CONSTRAINTS_P2_ENABLED` | `0` | Bật ALG-01/02 (SymPy). Đã đạt ngưỡng GO (catch 100%, false-reject 0%,
  p95 ≈ 15ms). Khuyến nghị bật `1` trên staging theo dõi, rồi production. |
| `ANSWER_SETS_ENABLED` | `0` | Bật nhánh so tập nghiệm/khoảng trong `answer_equivalence.compare_answers` (SET-01). |
| `MATH_CONSTRAINTS_ADVISORY` | `0` | Ghi log làn B; không đổi `certain` |
| `ANSWER_ALLOW_DEGREES` | `1` | Cho phép đáp án góc không ghi đơn vị khớp đáp án có `°`. |

Thứ tự rollout khuyến nghị: `MATH_CONSTRAINTS_CMP_ENABLED=1` → theo dõi
false-reject; sau đó `ANSWER_SETS_ENABLED=1`; cuối cùng
`MATH_CONSTRAINTS_PIPELINE=1`. Mỗi bước rollback chỉ cần đặt env về `0`.

`OPT-01` (LP khả nghiệm, scipy) hiện chỉ là API thuần, chưa nối vào pipeline.

## 8. Kiểm thử & benchmark

```powershell
$env:PYTHONPATH='E:\MathMind-AI'
$env:PYTHONIOENCODING='utf-8'

# Toàn bộ test ràng buộc (parser/target/units/equivalence/sets/CMP/trig/sandbox/pipeline)
.\.venv\Scripts\python.exe -m pytest `
    tests/test_math_constraints.py `
    tests/test_math_constraints_context.py `
    tests/test_constraint_equivalence.py `
    tests/test_constraint_intervals.py `
    tests/test_constraint_units.py `
    tests/test_constraint_completeness.py `
    tests/test_constraint_trig.py `
    tests/test_constraint_roots_extra.py `
    tests/test_constraint_sandbox.py `
    tests/test_constraint_pipeline.py -q

# Benchmark trap/valid (deterministic, không gọi LLM), chặn hồi quy trong CI
.\.venv\Scripts\python.exe scripts/evaluate_constraints.py `
    --min-trap 95 --max-false-reject 0 --show-failures

# Chỉ in ra console, không ghi report
.\.venv\Scripts\python.exe scripts/evaluate_constraints.py --no-write

# Benchmark riêng cho P2
$env:MATH_CONSTRAINTS_P2_ENABLED='1'
.\.venv\Scripts\python.exe scripts/evaluate_constraints.py `
    --trap data/evaluation/constraints/trap_p2_cases.csv `
    --valid data/evaluation/constraints/valid_p2_cases.csv `
    --json-out reports/math_constraints/benchmark_p2.json `
    --csv-out reports/math_constraints/benchmark_p2.csv
```

Benchmark hỗ trợ các `stage`: `pre_solve`, `geometry`, `roots`, `answer`,
`cmp` (CMP-01), `trig` (TRG-01/02), `compare` (so hai đáp án qua
`answer_equivalence`, cột `answer` vs cột `roots`). Stage `cmp` đo rule
*như khi được bật*; production vẫn gate bằng `MATH_CONSTRAINTS_CMP_ENABLED`.

Kết quả gần nhất:

- 10 file test ràng buộc (`tests/test_math_constraints.py`,
  `tests/test_math_constraints_context.py`, `tests/test_constraint_*.py`):
  **189 passed** (riêng `test_math_constraints.py`: **124 passed**);
  `tests/test_constraint_benchmark.py` parametrize toàn bộ CSV: **176 trap + 168 valid cases**.
- Toàn bộ `tests/`: **pass (exit 0)**, không regression `verifier` /
  `math_tools` / `answer_equivalence`.
- Bộ mặc định: trap **176/176 (100%)**, valid **168/168 (false-reject 0.0%)**,
  precision = recall = F1 = **1.000**, p50 ≈ 1.1ms; p95 ≈ 8.1ms cho trap
  và p95 ≈ 8.6ms cho valid, **0 token**. Mọi request dưới 1.5s (ngưỡng sandbox).
- Bộ case đã phủ thêm các nhóm: `interval_bounds`, `set_union`,
  `unit_conversion`, `mixed_units` (chỉ ca hợp lệ vì UNIT-02 là advisory),
  `param_degenerate`, `sign_error`.
- Pipeline sau `warmup()`: p50 ≈ 0.6ms, p95 ≈ 2ms cho case thường; biểu thức
  vượt ngân sách trả `SBOX-00 UNKNOWN` trong ≤ 1.5s, process không treo.
- P2 (bật thử, corpus 38 trap + 40 valid): trap **38/38 (100%)**,
  valid **40/40 (false-reject 0.0%)**, p50 ≈ 11ms, p95 ≈ 15ms, **0 token**.
  → P2 **đã đạt ngưỡng GO** (catch ≥ 95%, false-reject = 0%, p95 < 20ms).
  Khuyến nghị bật `MATH_CONSTRAINTS_P2_ENABLED=1` trên staging theo dõi 1–2 tuần,
  sau đó bật production. Rollback là đặt env về `0`, không cần deploy code.

Báo cáo: `reports/math_constraints/benchmark_latest.json|csv`,
`reports/math_constraints/benchmark_p2.json|csv`. JSON có `schema_version`,
`generated_at`, `git_commit`, confusion matrix và precision/recall/F1.

## 9. Giới hạn đã biết

- Chỉ kiểm tra đáp án cuối cùng; lời giải trung gian không bị soi.
- Làn B chỉ ghi cảnh báo, không bao giờ chặn.
- Oxy/Oxyz/SOLID cần dữ kiện rõ; thiếu toạ độ/số liệu → `UNKNOWN`.
- GEO-12/19/21 đọc từ text có thể bỏ sót nếu đề diễn đạt khác chuẩn; khi bỏ sót
  sẽ không kết luận (an toàn) chứ không chấm oan.
- CMP-01 chỉ áp dụng phương trình một ẩn bậc ≤ 4 với nghiệm chính xác; hệ,
  bất phương trình, tham số, nghiệm làm tròn đều bỏ qua (`UNKNOWN`).
- EQV-02 (numeric spot-check) không dùng để kết luận sai khi miền xác định hẹp
  hoặc biểu thức có nhánh; khi đó trả `UNKNOWN`.
- Sandbox worker khởi động lần đầu tốn ~2s (import SymPy). Luôn gọi
  `math_constraints.warmup()` ở startup khi bật `MATH_CONSTRAINTS_PIPELINE=1`.
- Toàn bộ thay đổi của lớp ràng buộc hiện **chưa commit**.

## 10. Thêm rule mới

1. Viết hàm thuần trong module phù hợp (`geometry_rules.py`, `advisory.py`,
   `analytic.py`, …), trả `ConstraintResult`.
2. Thiếu dữ kiện → `unknown_result`; chỉ `fail_result` khi chắc chắn.
3. Thêm test PASS/FAIL/UNKNOWN vào `tests/test_math_constraints.py`.
4. Thêm case vào `data/evaluation/constraints/trap_cases.csv` và
   `valid_cases.csv` (kỳ vọng `FAIL` hoặc `NO_FAIL`).
5. Chạy lại benchmark; giữ false-reject < 2% và p95 trong ngân sách.

## 11. Pha 6 — Bộ dữ liệu kiểm thử & Hồi quy

Pha 6 là phần hoàn chỉnh của Pha 5, tập trung vào bộ dữ liệu kiểm thử và hồi quy
tự động. Hai nhóm test được tách ra file độc lập:

### 6.1 Nhóm test Bẫy logic (Adversarial Traps)

File: ``tests/test_constraint_adversarial.py``

Mọi case trong ``data/evaluation/constraints/trap_cases.csv`` phải kết luận
**FAIL** (hệ đã bắt được bẫy), kèm rule_id đã khai báo trong cột
``expected_rule``. Nhóm bao quát:

- Chia hai vế cho ẩn số làm mất nghiệm (\(x^2 = x \rightarrow x = 1\), thiếu \(x = 0\)) — CMP-01.
- Quên loại nghiệm ngoại lai ở phương trình chứa ẩn ở mẫu hoặc căn thức — DOM-01/EXO-01.
- Biên luận tham số quên xét trường hợp hệ số \(a = 0\) — ALG-04.
- Nhầm lẫn giữa độ và radian (\(\sin(30)\) vs \(\sin(30^\circ)\)) — TRG-01/02.
- Và các bẫy còn lại (miền xác định, hình học, đơn vị, …).

Chỉ tiêu: **catch rate ≥ 95%** trên toàn bộ nhóm bẫy.

### 6.2 Nhóm test Tương đương hình thức (Equivalent Valid)

File: ``tests/test_constraint_equivalent.py``

Mọi case trong ``data/evaluation/constraints/valid_cases.csv`` phải **không**
kết luận FAIL (false-reject = 0%). Nhóm bao quát:

- Cùng một đáp án nhưng viết khác dạng: \(0.5\) vs \(\frac{1}{2}\);
  \(x \in (1; 2)\) vs \(1 < x < 2\); \(2\sqrt{3}\) vs \(\sqrt{12}\);
  \(\{1; 2\}\) vs \(\{2; 1\}\).
- Quy đổi đơn vị cùng chiều: \(40\text{ cm}\) vs \(0.4\text{ m}\);
  \(1\text{ km}\) vs \(1000\text{ m}\).
- Các trường hợp hợp lệ khác (miền xác định, hình học an toàn, …).

Chỉ tiêu: **false-reject = 0%** (invariant).

### Chạy test Pha 6

```powershell
$env:PYTHONPATH='E:\MathMind-AI'
$env:PYTHONIOENCODING='utf-8'

# Nhóm bẫy logic (6.1)
.\.venv\Scripts\python.exe -m pytest tests/test_constraint_adversarial.py -q

# Nhóm tương đương hợp lệ (6.2)
.\.venv\Scripts\python.exe -m pytest tests/test_constraint_equivalent.py -q

# Toàn bộ benchmark + invariant (Pha 5 + 6)
.\.venv\Scripts\python.exe -m pytest tests/test_constraint_benchmark.py -q

# Benchmark deterministic (CI gate)
.\.venv\Scripts\python.exe scripts\evaluate_constraints.py --min-trap 95 --max-false-reject 0 --show-failures
```

Khi branch được merge vào CI, bước benchmark trong
`.github/workflows/ci.yml` sẽ chặn build nếu trap < 95% hoặc valid false-reject > 0.

## 12. Kiểm tra từng bước, bóc đáp án LLM, self-correction & observability

### 12.1 Step-by-step verifier — `math_constraints/step_verifier.py`

So **tập nghiệm** của hai dòng liên tiếp bằng SymPy (`solveset`, và
`solve_univariate_inequality` cho bất đẳng thức):

| Rule | Ý nghĩa |
| --- | --- |
| `STEP-01` | Bước sau làm mất nghiệm (thu hẹp tập nghiệm) |
| `STEP-02` | Bước sau sinh nghiệm ngoại lai (mở rộng tập nghiệm) |
| `STEP-03` | Chia hai vế cho biểu thức chứa ẩn mà thiếu điều kiện `≠ 0` |
| `STEP-04` | Nhân hai vế bất phương trình với biểu thức chưa xét dấu |
| `STEP-00` | Toàn bộ chuỗi bước tương đương, hoặc chưa kết luận được (UNKNOWN) |

Dòng điều kiện (`x ≠ 0`) được nhận diện riêng, tự động loại nghiệm bị cấm khỏi
tập nghiệm trước khi so sánh. Không parse/solve được → `UNKNOWN`, không FAIL oan.

Một số quy ước để tránh FAIL oan:

- `log(x)` không ghi cơ số được hiểu theo **cơ số 10** (chương trình phổ thông
  Việt Nam) nếu cách hiểu log tự nhiên của SymPy cho kết quả khác; `ln` và
  `log_{n}` giữ nguyên.
- Các dòng liệt kê nghiệm liên tiếp (`x = 2` rồi `x = -2`) được gộp thành một
  tập trước khi so, tránh báo "mất nghiệm".
- Dòng chỉ chứa `\boxed{...}` (đáp án cuối) không tính là một bước biến đổi.

```python
from math_constraints import evaluate_answer, verify_solution_steps

verify_solution_steps(["x^2 = 4", "x = 2"])      # loss_of_solutions -> FAIL
verify_solution_steps(["x^2 = 4", "x = -2", "x = 2"])  # PASS (gộp nghiệm)
report = evaluate_answer(
    "Giải phương trình x^2 = 4",
    r"\boxed{2}",
    solution="x^2 = 4\nx = 2",                   # chạy thêm stage STEP
)
```

### 12.2 LLM output extractor — `math_constraints/answer_extractor.py`

Chuẩn hoá đầu ra thô của model về `list` giá trị:

| Input | Output |
| --- | --- |
| `\boxed{x = 2 \text{ (thoả mãn)}}` | `[2]` |
| `\boxed{x_1=1, x_2=2}` | `[1, 2]` |
| `x \in \{1; 2\}` | `[1, 2]` |
| `S = \{1, 2\}` | `[1, 2]` |
| `\boxed{\frac{1}{2}}` | `[0.5]` |
| `\boxed{\sqrt{2}}` | `["sqrt(2)"]` (giữ chính xác) |
| `\boxed{x = \pm 2}` | `[2, -2]` |
| `\boxed{x = 2 \text{ hoặc } x = -2}` | `[2, -2]` |
| `\boxed{(x,y)=(1,2)}` | `[(1, 2)]` (cặp có thứ tự) |
| `<think>…</think>\boxed{42}` | `[42]` |

Pipeline tự gọi extractor cho đáp án có dấu hiệu thô (`\boxed`, `\in`, `\text`,
`x_1`, `S = \{…\}`), không đổi hành vi với đáp án thường.

Nếu chuỗi **có** dấu hiệu thô mà không bóc được (ví dụ `x \in (1; 2)`,
`x \in \mathbb{R}`), pipeline trả `EXT-00 UNKNOWN` thay vì lặng lẽ dùng đáp án
thô — tránh chấm oan do parser số bắt nhầm số cuối.

### 12.3 Self-correction — `math_constraints/self_correction.py`

```python
from math_constraints import solve_with_self_correction

result = solve_with_self_correction(question, generate=my_llm_callable, attempts=2)
# result: success, attempts_used, best_output, best_status, best_report, history
```

Validator mặc định: `normalize_answer` → `evaluate_answer(..., solution=raw)`.
Lỗi cụ thể (`[STEP-01] …`) được chèn vào prompt giải lại bằng
`build_retry_prompt`; dừng ngay khi PASS, nếu không giữ kết quả tốt nhất
PASS > UNKNOWN > FAIL.

### 12.4 Observability + CLI

Bật ghi log JSONL (mặc định tắt):

```powershell
$env:MATH_CONSTRAINTS_OBSERVABILITY='1'
$env:MATH_CONSTRAINTS_OBSERVABILITY_PATH='reports/math_constraints/observability.jsonl'
```

`summarize_unknown()` trả `unknown_rate`, `by_rule`, `top_unknown_rules`,
`unknown_examples`. CLI test nhanh in rule + thời gian chạy:

```powershell
.\.venv\Scripts\python.exe tools\quick_test.py `
  "Giải phương trình x^2 = 4" "\boxed{2}" `
  --solution "x^2 = 4`nx = 2" --stats
```

### 12.5 Lọc dữ liệu SFT — `tools/filter_sft_data.py`

```powershell
.\.venv\Scripts\python.exe tools\filter_sft_data.py `
  --input raw.jsonl --output clean.jsonl --show-failures 5
```

Chỉ giữ mẫu `PASS`; thống kê `total / passed / failed_check /
failed_normalize / pass_rate`. Hỗ trợ JSON list và JSONL, tự đọc trường lời giải
(`solution`, `reasoning`, `response`, `steps`) để chạy thêm STEP.

### 12.6 Nối vào đường chạy production

`verifier.verify_answer(question, solution, final_answer)` giờ dùng cả `solution`:

- `ai_engine/orchestration/nodes.py` (node `verify`) và `rag_pipeline.py` đã
  truyền toàn văn lời giải.
- Khi pipeline mới bật, `evaluate_answer(..., solution=...)` chạy stage `steps`.
- Khi pipeline mới tắt, verifier vẫn gọi `check_solution_steps` sau `check_answer`.
- `ai_engine/math_tools/engine.py` kiểm tra `result.steps` trước khi đánh dấu
  `certain=False`.

Bật/tắt bằng biến môi trường (mặc định **bật**):

```powershell
$env:MATH_CONSTRAINTS_STEPS='0'   # tắt STEP khi cần hành vi cũ
```

Kết quả E2E: lời giải `x^2 = 4 → x = 2` trả `failed` kèm
`constraint_results = [{rule_id: STEP-01, ...}]`.

### 12.7 Bóc đáp án khoảng (interval) `(1; 2)` / `[1; 2]`

`answer_extractor` giờ nhận diện `x \in (1; 2)`, `x ∈ [1; 2)`, `\boxed{x \in (1; 2)}`
... và trả định dạng ``interval``, giữ nguyên chuỗi khoảng (không hiểu nhầm
thành cặp toạ độ). Lớp kiểm tra phía trên so sánh bằng
`math_constraints.intervals.parse_set` / `sets_equivalent`. Chuỗi vẫn không
bóc được (ví dụ `\mathbb{R}`) → `success=False`, pipeline đánh `EXT-00 UNKNOWN`.

```python
normalize_answer(r"x \in (1; 2)")      # {"format": "interval", "answer": ["(1; 2)"]}
normalize_answer(r"\boxed{x \in [1; 2)}")  # {"format": "interval", "answer": ["[1; 2)"]}
```

### 12.8 Solution Consistency Checker (P1)

`math_constraints/consistency.py`: `check_solution_consistency(question, solution,
final_answer)` chặn mâu thuẫn giữa kết luận lời giải và đáp án cuối:

- `CONS-01 FAIL`: lời giải kết luận `{2, -2}` nhưng đáp án cuối chỉ `{2}` (mất
  nghiệm), hoặc ngược lại.
- `CONS-00 UNKNOWN`: không parse được một bên.
- `CONS-01 PASS`: hai bên cùng tập giá trị.

Đã nối vào `verifier._apply_constraint_checks` — chạy khi có lời giải, bất
cứ pipeline mới bật hay tắt.

### 12.9 Self-correction nối vào retry orchestration

`ai_engine/orchestration/nodes.py` thêm node `self_correct`; `graph.py`
điều hướng `evaluate_local --NEED_RETRY--> self_correct --> evaluate_retry`.

- Lần 1 LLM trả lời sai → evaluator đánh `NEED_RETRY`.
- Node `self_correct` gọi `solve_with_self_correction`: sinh lại lời giải, kiểm
  tra bằng pipeline ràng buộc, giữ kết quả tốt nhất (PASS > UNKNOWN > FAIL).
- Số lần sửa tối đa qua `MATH_CONSTRAINTS_SELF_CORRECT_ATTEMPTS` (mặc định 1,
  giới hạn 3).

Bật/tắt tentativa sửa bằng biến môi trường:

```powershell
$env:MATH_CONSTRAINTS_SELF_CORRECT_ATTEMPTS='1'
```

### 12.10 P0/P1 hình học: Theorem Engine, Planner, Obligation Tracking

- `math_constraints/geometry_theorem.py` (Theorem Engine): kho định lý
  (Pythagoras, Talet, đồng dạng, tiếp tuyến, góc nội tiếp...), mỗi định lý
  có điều kiện áp dụng + kết luận; `check_theorem_applies`, `suggest_theorems`.
- `math_constraints/geometry_planner.py` (Proof Planner): `ProofPlanner.plan_proof(givens,
  goal)` sinh các bước `apply_theorem` → suy ra kết luận → thêm vào dữ kiện,
  dừng khi đạt mục tiêu hoặc hết định lý.
- `math_constraints/geometry_obligation.py` (Proof Obligation Tracking):
  `ObligationTracker` theo dõi `open` / `proven` / `blocked`, sinh `ConstraintReport`
  (rule `OBL-xx`) cho hệ thống chấm điểm.
- `math_constraints/consistency.py` (P1 Consistency Checker) dùng chung cho
  đại số và hình học: đối chiếu kết luận chứng minh với đáp án cuối.

### 12.11 Web UI / admin: xem rule, latency, tỷ lệ UNKNOWN

Thêm endpoint admin (bảo vệ bằng `is_superuser`):

- `GET /admin/constraints/stats`: `observability_enabled`, `log_path`,
  `total`, `passed`, `failed`, `unknown`, `unknown_rate`, `by_rule`,
  `top_unknown_rules`, `unknown_examples`.
- `POST /admin/constraints/reset-log`: xoá log JSONL.

Cần bật ghi log trước:

```powershell
$env:MATH_CONSTRAINTS_OBSERVABILITY='1'
```

