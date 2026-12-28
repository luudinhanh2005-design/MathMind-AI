# Báo cáo Phần 3 — Thanh trượt tham số m, mốc phát sáng, bộ giải biện luận

Ngày: 22/12/2026. Trạng thái: đã triển khai backend + frontend + test + build APK debug.

## 1. Đã làm

### Backend
- `ai_engine/steps/parameter.py`: builder biện luận tham số `m` bằng SymPy.
  - Dạng A: phương trình bậc hai ẩn `x` có `m` (`x² - 2x + m = 0`, `(m-1)x² - 2x + m = 0`...).
    Tính `Δ = b² - 4ac`; giải `Δ > 0`, `Δ = 0`, `Δ < 0`, `Δ ≥ 0`; xét riêng `a = 0` (khi `a` chứa `m`) và loại/không loại đúng theo điều kiện đề.
  - Dạng B: đường thẳng và parabol chứa `m` (`y = x + m` và `y = x²`...). Lập phương trình hoành độ giao điểm, biện luận `Δ` theo số giao điểm (2 điểm phân biệt, tiếp xúc, không cắt, có điểm chung).
  - Trả lời giải 5 bước (`solution.steps`), kết luận, và `visualizations` spec có `parameters: m` (khoảng lấy từ nghiệm biện luận nới 2 đơn vị mỗi bên) + `parameter_milestones`.
  - Đề không khớp chắc chắn hoặc có điều kiện phụ (trái dấu, dương, tổng/tích...) → trả `None`, giữ luồng cũ.
  - Đăng ký đầu `_BUILDERS` trong `ai_engine/steps/builder.py` (trước `quadratic`).
- `ai_engine/steps/normalize.py`: `make_solution` nhận thêm `visualizations` tùy chọn.
- `backend/app/core/engine.py`: `_build_visualizations` ưu tiên `solution["visualizations"]` và validate bằng `VisualizationSpec` + `validate_spec`; nếu không có mới fallback `graph` cũ.
- `backend/app/schemas/visualization.py`:
  - `ParameterMilestone` (`name`, `value`, `label`, `note`, `kind`, `x`, `y`, `color`).
  - `VisualizationSpec.parameter_milestones`.
  - `VisualizationMarker.highlight` (bool) và `note` (str).
- `backend/app/services/visualization_engine.py`:
  - `validate_spec` kiểm tra mốc dùng đúng tên tham số và giá trị nằm trong `[min, max]`.
  - `evaluate_spec` khi giá trị tham số trùng mốc (sai số `1e-6`) thì thêm marker `kind="milestone"`, `highlight=true`, `note`, và `analysis.active_milestones`.
- Backend LAN đã restart với code mới (`0.0.0.0:8000`).

### Frontend
- `frontend/src/types/visualization.ts`: thêm `VizParameterMilestone`, `parameter_milestones`, marker `highlight`/`note`.
- `frontend/src/lib/visualizationCore.ts`:
  - `hasParameterMilestones`, `activeMilestones`.
  - `clampParameter` nhận danh sách mốc để bắt dính khi kéo gần.
- `frontend/src/lib/visualization.ts`: evaluator cục bộ (mathjs) thêm marker phát sáng + chú thích khi tham số đúng mốc.
- `frontend/src/components/visualization/VisualizationCard.tsx`:
  - Chip mốc bấm được dưới thanh trượt (bấm → nhảy đúng giá trị mốc, chip sáng khi đang đúng mốc).
  - Hộp chú thích (role `status`) chỉ hiện khi tham số đúng mốc, ẩn khi khác mốc.
  - Nút "Chạy thử"/"Dừng": quét tham số từ `min` → `max`, dừng ngắn tại mỗi mốc rồi trả về giá trị ban đầu.
  - Kéo thanh trượt gần mốc thì bám vào mốc.
- `frontend/src/components/visualization/Graph2DCanvas.tsx`: vòng sáng pulse (`.viz-milestone-halo`) quanh marker mốc; marker mốc không bị làm mờ khi tô sáng theo bước giải. Đặt `preserveAspectRatio={false}` để trục và nhãn số hiển thị đúng theo viewport, không bị dồn nhãn trục hoành.
- `frontend/src/index.css`: hiệu ứng `viz-milestone-pulse` (có tôn trọng `prefers-reduced-motion`).
- `frontend/src/pages/Solver.tsx`: tự mở đồ thị khi spec có `parameter_milestones` (không chỉ parabol đơn thuần).

### Kiểm thử đã thêm
- `tests/test_parameter_solver.py` (8 test): dạng A, dạng B, nghiệm kép/vô nghiệm/có nghiệm, trường hợp `a = 0`, đề không nhận dạng, thứ tự builder, validate/evaluate mốc.
- `frontend/src/components/visualization/ParameterSandbox.test.tsx` (5 test): nhận diện mốc, bắt dính, marker phát sáng, chip/chú thích/nút Chạy thử, spec không mốc.

## 2. Kết quả kiểm tra

| Kiểm tra | Kết quả |
|---|---|
| `pytest` các file liên quan (parameter, visualization engine/API/phase34, v2 solution steps) | **80 passed** (đợt đầu); **178 passed** ở 5 file liên quan sau khi sửa các trường hợp còn lại |
| `vitest run` toàn bộ frontend | **25 file / 141 test passed** |
| `npx tsc --noEmit` | đạt |
| `npm run build` (web) | đạt |
| `npm run build:android` + `npx cap sync android` | đạt; asset Android chứa chuỗi "Mốc đặc biệt", "Chạy thử", `parameter_milestones`, `preserveAspectRatio` |
| `gradlew assembleDebug` (sau khi sửa các trường hợp còn lại) | **BUILD SUCCESSFUL**; APK `frontend/android/app/build/outputs/apk/debug/app-debug.apk` (6.941.009 bytes, 22/12/2026 02:39); asset Android `Graph2DCanvas-CfZQRX9T.js` chứa renderer SVG nhẹ `milestone-clip` |
| API LAN `POST /api/math/solve` với 2 bài mẫu | đúng kết luận, 5 bước, 1 visualization, mốc đúng |

### Kiểm tra trên giao diện web (Chromium, Vite `127.0.0.1:5173`)
- Bài A "Tìm m để phương trình x² - 2x + m = 0 có 2 nghiệm phân biệt":
  - Kết luận `m < 1`; đồ thị tự mở; thanh trượt `m ∈ [-1; 3]`, giá trị ban đầu `m = 0`.
  - Bấm chip `m = 1`: thanh trượt về đúng `1`, chip có `aria-pressed="true"`, hiện chú thích "m = 1: Δ = 0: phương trình có nghiệm kép x = 1 (parabol tiếp xúc trục hoành)."; marker tại `(1; 0)` có vòng sáng `viz-milestone-halo`, computed `animation-name: viz-milestone-pulse`, `transform` thay đổi theo animation.
  - Bấm "Chạy thử": nút chuyển thành "Dừng", giá trị `m` chạy (quan sát thấy `-0.997` rồi dừng ngắn tại mốc `m = 1` để hiện chú thích + vòng sáng).
- Bài B "Tìm m để đường thẳng y = x + m cắt parabol y = x² tại 2 điểm phân biệt":
  - Kết luận `m > -1/4`; đồ thị tự mở; thanh trượt `m ∈ [-2.25; 1.75]`, giá trị ban đầu `m = 0.75`.
  - Bấm chip `m = -1/4`: thanh trượt về `-0.25`, chú thích "Δ = 0: đường thẳng tiếp xúc parabol tại điểm (1/2; 1/4)."; quan sát trên ảnh thấy vòng sáng vàng tại điểm tiếp xúc `(0.5; 0.25)`.

Ảnh:
- `reports/parameter_sandbox/01-chay-thu-dang-quet.png` — đang chạy thử (nút "Dừng", thanh trượt đang quét).
- `reports/parameter_sandbox/01-moc-m1-phat-sang.png` — bài A tại mốc `m = 1`: chip sáng, chú thích, vòng sáng quanh điểm tiếp xúc.
- `reports/parameter_sandbox/02-tuong-giao-moc-m-am-1-4.png` — bài B tại mốc `m = -1/4`: đường thẳng tiếp xúc parabol, vòng sáng + chú thích.

## 3. Bổ sung kiểm tra các trường hợp còn lại (22/12/2026)

### 3.1. Kéo tham số mượt trên điện thoại
- **Nguyên nhân giật**: mỗi lần đổi `m`, `Graph2DCanvas` cũ (Mafs) dựng lại toàn bộ lưới, nhãn trục, điểm và nhãn; đo trên Chromium dev (StrictMode) ~27–34 ms/lần, `Graph2DCanvas` chiếm ~15 ms.
- **Đã sửa**:
  - `frontend/src/components/visualization/Graph2DCanvas.tsx`: thêm `MilestoneGraphCanvas` — renderer SVG nhẹ cho đồ thị 2D có `parameter_milestones` (lưới trục/nhãn tự vẽ theo viewport, đường cong, điểm, vòng sáng `.viz-milestone-halo`); đồ thị thường vẫn dùng Mafs, thêm `StaticCartesianGrid` memo.
  - `frontend/src/lib/graphing.ts`: cache biểu thức đã biên dịch (`makeFunction`), tinh chỉnh cực trị bằng chia đôi đạo hàm nên vẫn chính xác khi giảm số mẫu quét.
  - `frontend/src/lib/visualization.ts`: biên dịch mỗi biểu thức explicit một lần cho cả mẫu, marker, giao điểm; giảm số điểm quét (`160` mẫu đồ thị, `160` tìm nghiệm, `100` tìm cực trị, `160` giao điểm).
- **Đo trên bản build production** (`npm run build` + `vite preview`, Chromium viewport 390×844, DPR 1, không tràn ngang `scrollWidth = 390`):
  - 60 lần đổi `m` liên tiếp: trung bình **3,24 ms/lần**, p50 3,0 ms, p95 5,6 ms, max 7,4 ms.
  - Quét 60 khung `requestAnimationFrame`: khoảng cách khung trung bình **10,7 ms**, p95 **16,7 ms**; thời gian xử lý mỗi lần cập nhật trung bình **3,16 ms**, max 5,9 ms.
  - Bấm chip `m = 1 (a = 0)`: thanh trượt về `1`, chip `aria-pressed=true`, chú thích hiện đúng; bấm chip mốc khác khi đang kéo cũng cập nhật đúng.
- **Lưu ý**: đây là đo trong Chromium trên máy tính ở khung điện thoại, dùng sự kiện `input` mô phỏng theo nhịp `requestAnimationFrame`, **không phải thao tác chạm thật trên điện thoại Android** (không có thiết bị/emulator kết nối). Cần cài APK mới lên máy Android trong LAN để xác nhận lại cảm giác kéo thật.

### 3.2. Xử lý `a = 0`
- **Lỗi phát hiện**: `math_constraints.parser.extract_equations` cắt từ tiếng Việt nên dán chữ `m` trong "Tìm m" vào hệ số, biến `x² - 2x + m = 0` thành `m*x² + ...` và báo sai `m = 0 thì a = 0`; với `(m-1)x² - 2x + m = 0` báo sai thêm `m = 0`. Ngoài ra `mx^2` (viết liền) bị bỏ qua do bộ phân tích không tách `mx`.
- **Đã sửa**:
  - `ai_engine/steps/parameter.py`: thêm `extract_math_equations(question)` dùng chung; bổ sung `split_symbols` và cho phép tên viết liền gồm các biến `m, x, y` (như `mx`) để tách đúng `mx^2`.
  - `math_constraints/checklist.py`: `parameter_boundary_items` dùng `extract_math_equations` (có fallback parser cũ), tìm ký hiệu theo tên, chỉ nhận nghiệm thực của `a = 0`, trả kèm `values`.
- **Kết quả**:
  - `x² - 2x + m = 0`: không có biên `a = 0` (`bien_tham_so = na`, Chấm bài không trừ `quen_truong_hop_a_bang_0`).
  - `(m-1)x² - 2x + m = 0`: chỉ `m = 1 thì a = 0` (không còn `m = 0`).
  - `mx^2 - 2(m-1)x + m + 1 = 0`: chỉ `m = 0 thì a = 0`.

### 3.3. Nối cảnh báo `a = 0` với Tem kiểm chứng và Chấm bài
- `math_constraints/checklist.py`: thêm `solution_all_text` (gom tiêu đề, thân bước, math, gợi ý) và `mentions_parameter_boundary` (nhận biết `a = 0`, `a = m = 0`, "bậc nhất", "không còn là phương trình bậc hai", hoặc xét đúng giá trị `m` làm `a = 0`; không bắt nhầm `m = -4` trong biến đổi). Trong `build_checklist`, nếu đề có biên `a = 0` mà lời giải có nội dung nhưng không nêu xét `a = 0` → nhóm `bien_tham_so` thành **fail** với thông điệp "Chưa xét trường hợp a = 0. ..."; nếu có xét → **pass** kèm giá trị `m` đúng.
- `backend/app/services/exam_grader.py`: `_mentions_a_zero(solution, question)` dùng chung `mentions_parameter_boundary`; bỏ regex rộng `\bm\s*=\s*[-+]?\d+` từng khớp nhầm.
- **Kết quả API/UI**:
  - Tem kiểm chứng câu `(m-1)x² - 2x + m = 0`: `bien_tham_so = pass`, "m = 1 thì a = 0: phương trình trở thành bậc nhất -2x + 1 = 0, cần xét riêng."
  - Chấm bài bài làm bỏ qua `a = 0` (có `m = -4` trong biến đổi): trừ 0,25đ `quen_truong_hop_a_bang_0` với bằng chứng đúng `m = 1`, điểm 9,75.
  - Chấm bài bài làm có "Xét m = 1..." hoặc "Xét a = m = 0...": không trừ, điểm 10.
  - Chấm bài câu `x² - 2x + m = 0` (hệ số `a = 1`): không trừ oan, điểm 10.
- **Test mới**: `test_checklist_links_parameter_boundary_to_solution`, `test_parameter_boundary_ignores_constant_a`, `test_parameter_boundary_uses_correct_a_zero_value`, `test_verification_checklist_flags_missing_a_zero_case`, `test_verification_checklist_does_not_flag_false_a_zero_when_a_is_constant` (cùng các test cũ được giữ).
- **Kết quả chạy lại**: `pytest` 5 file liên quan (parameter, exam_grader, verification_checklist, math_constraints, exam_api) **178 passed**; `vitest run` toàn bộ **25 file / 141 test passed**; `tsc` và `npm run build` đạt.

Ảnh bổ sung:
- `reports/parameter_sandbox/05-mobile-keo-tham-so-a0.png` — khung 390×844: thanh trượt, chip mốc `m = 1 (a = 0)`, chú thích và đồ thị.
- `reports/parameter_sandbox/06-cham-bai-canh-bao-a0.png` — Chấm bài trừ 0,25đ đúng `a = 0` tại `m = 1`.
- `reports/parameter_sandbox/07-tem-kiem-chung-a0.png` — Tem kiểm chứng nhóm biên tham số `pass` với `m = 1`.

## 4. Chưa kiểm được / lưu ý
- **Chưa chạy APK trên thiết bị/emulator Android**: `adb devices` không có thiết bị nào kết nối. APK đã build và chứa đúng asset mới, nhưng chưa cài/chạy thực tế trên điện thoại nên chưa xác nhận thao tác kéo mượt trên máy Android thật. Cần cài `frontend/android/app/build/outputs/apk/debug/app-debug.apk` lên điện thoại trong LAN và thử lại 2 bài mẫu.
- Chưa quan sát trọn chu kỳ "Chạy thử" đến lúc tự trả về giá trị ban đầu vì tab preview bị ẩn nên trình duyệt tạm dừng `requestAnimationFrame`; đã thấy nút chuyển "Dừng", thanh trượt chạy và dừng tại mốc.
- Builder chỉ nhận 2 dạng chặt (phương trình bậc hai có `m`; tương giao đường thẳng – parabol có `m`) và các điều kiện số nghiệm/giao điểm cơ bản; đề có điều kiện phụ hoặc dạng khác trả `None` để dùng luồng cũ.
- Với hệ số chứa `m` cho nghiệm vô tỉ (ví dụ `(m-1)x² - 2x + m = 0`), kết luận có thể hiển thị số thập phân rút gọn thay vì căn thức; các bài mẫu trong kế hoạch cho kết quả chính xác `m < 1` và `m > -1/4`.
