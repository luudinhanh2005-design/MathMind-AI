# Báo cáo Phần 2 — Chấm bài & Bắt bẫy mất điểm (Exam Grader)

Ngày kiểm tra: 22/12/2026. Trạng thái: đã làm xong, đã kiểm tra trên web LAN và build lại APK.

> Lưu ý: các ảnh trong báo cáo này chụp **trước khi sửa lỗi hiển thị công thức/font** (còn thấy `$...$` thô).
> Ảnh sau khi sửa và kiểm chứng nằm ở `reports/fix_font_math/BAO_CAO.md`.

## 1. Đã làm gì

### Backend
- `backend/app/content/exam_rubric.json`: bảng luật trừ điểm (dữ liệu, không hardcode trong code).
  Thang 10, mặc định trừ `0.25đ` mỗi lỗi; mỗi luật có `code`, `label` tiếng Việt, `points`, `grades`
  (`lop10` / `thpt`), `rule_ids` (luật `math_constraints` liên quan) và `fix` (cách sửa).
  **Cập nhật version 2 (22/12/2026)**: đối chiếu văn bản *QUY ĐỊNH TRỪ ĐIỂM CHUYÊN MÔN & TRÌNH BÀY
  BÀI TỰ LUẬN MÔN TOÁN* (người dùng cung cấp). Gồm 7 luật máy tự kiểm tra được (trừ 0,25đ/lỗi:
  thiếu ĐKXĐ, quên đối chiếu ĐKXĐ, quên `a = 0`, kết luận thiếu nghiệm, kết quả cuối chưa đúng,
  biến đổi giữa các bước không tương đương, kết quả không hợp lệ theo điều kiện đề) và 25 mục
  `manual_rules` để giáo viên xem (vẽ hình, chứng minh thiếu căn cứ, Vi-ét, Parabol, đơn vị,
  làm tròn π, viết tắt...). Quy tắc "sai trên, dưới bỏ" được áp dụng một phần: có lỗi biến đổi
  bước trên thì hệ thống bỏ trừ các lỗi kết luận/kết quả phía dưới.
- `backend/app/services/exam_grader.py`: bộ chấm 2 lớp.
  - **Lớp máy (bằng chứng)**: chạy `math_constraints` trong sandbox
    (`roots` → DOM-01..04/EXO-01, `missing_roots` → CMP-01, `answer` → DOM-05..11/EXO-02,
    `steps` → STEP-01..04) và đối chiếu đáp án do SymPy giải (`solver_first.try_solve`).
    Mọi khoản trừ điểm đều kèm mã luật + lời giải thích bằng chứng + đoạn bài làm liên quan.
    Chưa đủ bằng chứng thì ghi `needs_review` ("Cần giáo viên xem"), không trừ điểm.
  - **Lớp AI (trình bày, tùy chọn)**: bật bằng `EXAM_GRADER_AI_ENABLED=1` (mặc định tắt).
    LLM chỉ được gợi ý mã luật kèm **trích dẫn nguyên văn** đúng một đoạn trong bài làm; góp ý
    không có nguyên văn hoặc sai mã bị bỏ. LLM không tự cho điểm.
- `backend/app/models/exam.py`: bảng `exam_gradings` (user, đề, bài làm, OCR, điểm, lỗi, thời gian).
- `backend/app/api/exam.py` + nối vào `backend/app/main.py`:
  - `POST /api/exam/grade`: nhận JSON (`question`, `student_solution`, `grade`, `subject`) hoặc
    multipart có `student_image`; có ảnh thì đọc chữ viết tay (`mode=handwriting`) và trả `ocr_text`.
  - `GET /api/exam/history`: lịch sử chấm gần đây của tài khoản đang đăng nhập (kể cả phiên khách).
  - `GET /api/exam/rubric`: bảng luật đang dùng.
  - Chỉ lưu lịch sử khi request có tài khoản; không đăng nhập vẫn chấm được nhưng `saved=false`.

### Frontend
- `frontend/src/pages/ErrorDetection.tsx` làm lại thành trang **Chấm bài & Bắt bẫy mất điểm**:
  - Nút **Chụp ảnh bài làm** (dùng lại `CameraCaptureModal`) và **Chọn ảnh**; ảnh được đọc chữ
    viết tay, hiện ô "Văn bản đọc được từ ảnh (sửa nếu sai)" để sửa trước khi chấm; OCR lỗi/rỗng
    thì hiện cảnh báo và chuyển sang nhập tay.
  - Ô đề bài, ô bài làm, chọn thang **Vào 10 / Tốt nghiệp THPT**.
  - Kết quả: điểm dự kiến dạng `9,5/10`, danh sách lỗi đỏ `-0,25đ` kèm nhãn "Bằng chứng SymPy"
    (mã luật), đoạn bài làm và bước liên quan; nút **Sửa lỗi này** mở gợi ý cách sửa.
    Bài đúng hiện 10/10 "Không phát hiện lỗi mất điểm". Có mục "Cần giáo viên xem" và
    "Nhận xét từng bước".
  - **Lịch sử chấm gần đây**: lưu và bấm lại để xem kết quả cũ; hiện chip "Đã lưu lịch sử",
    hoặc "Chưa lưu lịch sử — đăng nhập để lưu lại" nếu chưa có phiên.
- Menu trái: mục `/error-check` đổi nhãn "Sửa lỗi" → **"Chấm bài"** (icon `ClipboardCheck`).
- Trang chủ: thêm thẻ "Chấm bài & Bắt bẫy mất điểm" có liên kết tới `/error-check`.

## 2. Kết quả kiểm tra

### Test tự động
- `pytest tests/test_exam_grader.py tests/test_exam_api.py`: **21 passed**
  - 15 test cho bộ chấm (bài đúng 10đ, thiếu ĐKXĐ căn/phân thức, nghiệm ngoại lai, quên `a = 0`,
    có xét `a = 0`, thiếu nghiệm, sai kết quả, sai dấu, bước biến đổi sai, chữ OCR không dấu,
    lớp AI tắt mặc định, AI bịa trích dẫn bị bỏ, rubric là dữ liệu, input rỗng).
  - 6 test API (rubric, chấm JSON + lưu lịch sử, chấm ảnh qua OCR, ảnh không đọc được trả 400,
    không đăng nhập không lưu, thiếu trường trả 400).
- `vitest src/pages/ExamGrader.test.tsx`: **1 passed** (render trang có đủ ô/nút/thang chấm/lịch sử).
- `npm run build`: pass. Build lại APK debug: `BUILD SUCCESSFUL`
  (`frontend/android/app/build/outputs/apk/debug/app-debug.apk`).

### Thử API thật (backend LAN, ảnh bài làm mẫu)
Ảnh mẫu `reports/exam_grader/bai-lam-mau.png` viết tay (font Ink Free) cho bài
`√(2x-1) = x-2`, kết luận `Vay x = 1, x = 5` (thiếu điều kiện, kết luận cả nghiệm ngoại lai x = 1):

- OCR chữ viết tay: `provider: gemini`, `model: gemini-3.5-flash-lite`, đọc đúng cả 5 dòng:
  `$\sqrt{2x - 1} = x - 2$ ... $x = 1, x = 5$ ... Vay $x = 1, x = 5$`.
- `POST /api/exam/grade` (multipart ảnh + câu hỏi): 14,5 giây; điểm **9,5**; 2 lỗi:
  - `Thiếu điều kiện xác định` (`-0,25đ`, DOM-02): "Đề có căn thức nên phải ghi điều kiện xác định..."
  - `Kết luận nghiệm ngoại lai` (`-0,25đ`, EXO-01): "Nghiệm 1 không thỏa mãn phương trình ban đầu."
- `GET /api/exam/history` sau khi chấm bằng phiên khách: trả đúng bản ghi vừa chấm (total = 1).
- Bài tham số `mx² - 2mx + m + 1 = 0`: **9,75**, lỗi `quen_truong_hop_a_bang_0` (ALG-01).
- Bài đúng `x² - 5x + 6 = 0`: **10**, không có lỗi trừ.

### Thử trên giao diện (4 bài mẫu + lịch sử)
1. `01-cham-bai-can-thuc.png`: bài `√(2x-1) = x-2` thiếu ĐKXĐ và kết luận x = 1 (ngoại lai) → **9,5/10**,
   2 lỗi `-0,25đ` kèm bằng chứng DOM-02, EXO-01.
2. `02-quen-a-bang-0.png`: bài tham số xét `m ≠ 0` nhưng quên `a = 0` → **9,75/10**, lỗi `-0,25đ` ALG-01
   ("m = 0 thì a = 0 và b = 0...").
3. `03-bai-dung-10d.png`: bài `x² - 5x + 6 = 0` làm đúng → **10/10**, không trừ oan.
4. `04-goi-y-sua-loi.png`: bấm "Sửa lỗi này" mở gợi ý cách ghi điều kiện xác định.
5. `05-lich-su-cham.png`: lịch sử lưu 2 bài gần nhất (9,75 và 9,5), bấm lại được để xem.
6. `06-anh-bai-lam-ocr.png` + `07-ket-qua-tu-anh.png`: gắn ảnh bài làm mẫu, ô OCR sửa được,
   bấm chấm ra 9,5/10 như trên.

## 3. Giới hạn và lưu ý

- **OCR chữ viết tay**: lần đọc thành công dùng Gemini (14,5 giây). Các lần sau trong ngày bị bộ
  đếm quota phía app báo `hết quota ngày` (giới hạn ngày của cấu hình), OpenRouter chưa có key,
  Ollama không chạy, nên app hiện cảnh báo OCR và cho sửa/nhập tay — đúng thiết kế. Ảnh 06 minh họa
  trạng thái cảnh báo với văn bản OCR của lần đọc thành công trước đó được đặt lại để chấm.
- **Lớp AI trình bày** đang tắt mặc định (`EXAM_GRADER_AI_ENABLED=0`) vì model local không chạy;
  phần trừ điểm hoạt động hoàn toàn bằng SymPy/math_constraints. Bật cờ này khi LLM sẵn sàng.
- Chưa thử trên điện thoại Android thật; đã build lại APK debug để cài thử.
- Bài không phải phương trình chuẩn (chứng minh, hình học...) sẽ được chấm ở mức trình bày; nếu
  không đủ dữ kiện máy sẽ ghi "Cần giáo viên xem" thay vì trừ điểm.

## 4. Ảnh màn hình

- `01-cham-bai-can-thuc.png`
- `02-quen-a-bang-0.png`
- `03-bai-dung-10d.png`
- `04-goi-y-sua-loi.png`
- `05-lich-su-cham.png`
- `06-anh-bai-lam-ocr.png`
- `07-ket-qua-tu-anh.png`
- `bai-lam-mau.png` (ảnh bài làm mẫu dùng để thử OCR)
