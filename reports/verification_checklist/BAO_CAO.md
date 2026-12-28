# Báo cáo Phần 1 — Tem kiểm chứng toán học (Verified Step-by-Step)

Ngày thực hiện: 21/12/2026.

## 1. Đã làm

**Backend**
- Thêm `math_constraints/checklist.py`: gom kết quả kiểm chứng thành 4 nhóm cho giao diện:
  1. Điều kiện xác định (`DOM-01..04`, `DOM-08`);
  2. Nghiệm ngoại lai — thử lại nghiệm gốc (`EXO-01`, `EXO-03`);
  3. Biên tham số `a = 0` (`ALG-01` + xét riêng `a = 0` khi hệ số bậc hai chứa `m`);
  4. Tương đương từng bước (`STEP-01..04`, `CONS-01`).
- Trạng thái mỗi nhóm: `pass` / `fail` / `unknown` / `na` (không áp dụng). Nhóm chưa chạy được luật thì để `unknown`/`na`, không hiện dấu đạt giả.
- Tự bổ sung bằng chứng còn thiếu (thử nghiệm vào phương trình gốc, kiểm tra đáp án, kiểm tra từng bước) trong sandbox có giới hạn thời gian.
- `verifier.py`: `VerificationResult` có thêm `checklist`; vẫn tạo checklist khi kết quả đã `FAIL` từ trước; gom thêm lỗi `DOM/EXO` vào lý do `failed`.
- `backend/app/schemas/math.py`: `VerificationSchema` thêm trường `checklist`.
- `backend/app/core/engine.py`: gắn checklist cho mọi đường trả kết quả (`/api/math/solve`, `/api/math/solve/stream`, math tools, hình học tất định).
- `ai_engine/orchestration/nodes.py`: giữ lại `constraint_results` + `checklist` từ `verifier`.

**Frontend**
- Thêm `frontend/src/components/solver/VerificationChecklist.tsx` — hộp "Tem kiểm chứng toán học" đặt ngay dưới tiêu đề lời giải (và trên câu trả lời khi bài không có lời giải từng bước).
- Hiển thị 4 nhóm với biểu tượng: ✅ đạt (xanh), ❌ lỗi (đỏ), ❓ chưa kiểm tra được (vàng), ➖ không áp dụng (xám); kèm tổng kết "Đã kiểm chứng bằng SymPy" hoặc "Phát hiện N lỗi cần sửa".
- `frontend/src/types/solution.ts`, `frontend/src/lib/solverSession.ts`: thêm kiểu dữ liệu checklist; `Solver.tsx`: lưu và khôi phục verification của phiên giải.

## 2. Kiểm tra tự động

| Kiểm tra | Kết quả |
|---|---|
| `pytest tests/test_verification_checklist.py tests/test_verifier.py tests/test_step_verifier.py` | 72 passed |
| `vitest run VerificationChecklist.test.tsx solverSession.test.ts SolverView.test.tsx` | 24 passed |
| `npm run build` (frontend, gồm `tsc -b`) | Pass |

## 3. Thử 3 bài mẫu trên giao diện (Vite + backend LAN)

| Bài | Kết quả kiểm chứng trên app | Ảnh |
|---|---|---|
| `√(x-2) = x-3` | ✅ Điều kiện xác định (căn thức xác định tại `sqrt(5)/2 + 7/2`); ✅ Thử lại nghiệm gốc; ➖ Biên tham số; ➖ Từng bước | `01-can-bac-hai.png` |
| `(x²-4)/(x-2) = 0` | ✅ Điều kiện xác định (mẫu khác 0 tại `-2`); ✅ Thử lại nghiệm gốc; ➖ Biên tham số; ➖ Từng bước | `02-phan-thuc.png` |
| `x² - 5x + 6 = 0` | ➖ Điều kiện xác định (đề không có căn/phân thức/log); ✅ Thử lại nghiệm gốc (2 và 3); ➖ Biên tham số; ❓ Từng bước (bộ kiểm tra chưa parse được chuỗi bước của builder, báo trung thực "chưa kiểm tra được") | `03-bac-hai.png` |

Ghi chú: trường hợp lỗi (nghiệm ngoại lai `x = 1` của `√(2x-1) = x-2`; mẫu thức bằng 0 với `x = 2` của `(x²-4)/(x-2) = 0`; biên `m = 0` của `mx² - 2(m-1)x + m + 1 = 0`) đã được kiểm bằng unit test và gọi trực tiếp backend (`ensure_verification_checklist`) — hiển thị ❌ đỏ với nội dung lỗi tương ứng.

## 3b. Sửa lỗi hiển thị công thức (font/LaTeX)

- Nguyên nhân: math tool trả đáp án kiểu SymPy (`sqrt(5)/2 + 7/2`), được bọc thẳng vào
  `\boxed{...}` nên hiện chữ thô `\boxed{sqrt(5)/2 + 7/2}`; ngoài ra bộ tách LaTeX ở frontend
  chưa nhận diện `\boxed{...}` đứng lẻ ngoài `$...$`.
- Đã sửa: `ai_engine/orchestration/nodes.py` đổi đáp án sang LaTeX bằng `sympy.latex` trước khi
  bọc `\boxed`; `frontend/src/lib/mathText.ts` nhận diện `\boxed{...}` (có ngoặc lồng nhau);
  `math_constraints/checklist.py` đổi nghiệm kiểu SymPy trong lời nhắn sang `$...$` LaTeX;
  `VerificationChecklist.tsx` render chi tiết bằng `MathText` (KaTeX) nên hiện √5/2 + 7/2 đúng font toán.
- Kiểm tra: `pytest` 74 passed; `vitest` mathText + VerificationChecklist 23 passed; `npm run build`
  và build lại APK debug thành công; ảnh `01-can-bac-hai.png` là ảnh sau khi sửa.
- Ghi chú: nhãn tím "Freebuff" ở góc trên-trái ảnh là huy hiệu của khung xem trước trình duyệt,
  không phải của app (trên app điện thoại không có).

## 4. Ảnh màn hình

![Bài 1 — căn thức](01-can-bac-hai.png)

![Bài 2 — phân thức](02-phan-thuc.png)

![Bài 3 — bậc hai](03-bac-hai.png)

## 5. Cách chạy lại

- Backend: `cd backend && PYTHONUTF8=1 PYTHONIOENCODING=utf-8 PYTHONPATH="E:/MathMind-AI/backend;E:/MathMind-AI" "E:/MathMind-AI/.venv/Scripts/python.exe" -m uvicorn app.main:app --host 0.0.0.0 --port 8000`
- Web dev: `cd frontend && npm run dev -- --host 127.0.0.1 --port 5173` → mở `http://127.0.0.1:5173/solve`.
- App Android: build lại bằng `npm run build:android`, `npx cap sync android`, rồi `./gradlew assembleDebug`.
