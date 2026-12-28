# Báo cáo sửa lỗi hiển thị công thức và font chữ

Ngày kiểm tra: 22/12/2026. Trạng thái: đã sửa, đã kiểm tra trên trình duyệt (web LAN), đã build lại APK.

## 1. Hai lỗi đã xử lý

1. **Công thức toán bị in thành chữ thô** (`$\sqrt{2x - 1} = x - 2$`, `x^2`, ...):
   - Trang **Chấm bài**: phần "Đoạn bài làm", "Nhận xét từng bước", lời sửa lỗi, tóm tắt và lịch sử giờ vẽ công thức bằng KaTeX.
   - Sửa thêm lịch sử "Giải toán", đáp án bài học và phần xem lại câu sai khi luyện tập.
   - `mx^2` viết liền trong câu tiếng Việt giờ hiện thành mx².
2. **Font chữ phụ thuộc Google Fonts**:
   - Bỏ `@import` từ `fonts.googleapis.com`.
   - Đóng gói sẵn Inter, Be Vietnam Pro, JetBrains Mono (có bộ dấu tiếng Việt) bằng `@fontsource/*`; KaTeX vẫn dùng font nội bộ như trước.
   - Điện thoại không có mạng vẫn hiện đúng font.

## 2. Ảnh chứng minh

### Ảnh 1 — Công thức đã vẽ đúng trên trang Chấm bài
Đoạn bài làm, bằng chứng và 5 bước đều hiện công thức (căn, phân số, x², x = 1, x = 5); không còn `$` hay `\sqrt` thô.

![Công thức đã render](01-cong-thuc-da-render.png)

### Ảnh 2 — Lịch sử chấm cũng vẽ công thức
Dòng lịch sử "Giải phương trình √(2x − 1) = x − 2" hiển thị công thức, không còn chữ thô.

![Lịch sử công thức](02-lich-su-cong-thuc.png)

### Ảnh 3 — Kiểm chứng font chạy cục bộ
Bảng kiểm chứng đọc trực tiếp từ trang đang chạy:
- 0 yêu cầu tới `fonts.googleapis.com` / `fonts.gstatic.com`.
- 40 khai báo `@font-face` (KaTeX + Inter + Be Vietnam Pro + JetBrains Mono) đều trỏ file nội bộ.
- 14 file `.woff2` tải từ chính máy chủ web (`127.0.0.1:5173`); đang nạp: KaTeX_Main, KaTeX_Math, Inter, Be Vietnam Pro, JetBrains Mono.
- 0 ký hiệu `$` hoặc lệnh `\...` thô; 8 công thức đang vẽ bằng KaTeX.
- Chữ tiếng Việt có dấu hiển thị đúng.

![Kiểm chứng font cục bộ](03-kiem-chung-font-cuc-bo.png)

## 3. Kiểm tra đã chạy

- `npx tsc -b`: đạt.
- Vitest 3 file (`mathText.test.ts`, `ExamGrader.test.tsx`, `VerificationChecklist.test.tsx`): 24/24 test đạt.
- `npm run build:android` và `npx cap sync android`: đạt; thư mục `android/app/src/main/assets/public/assets` có 37 file `.woff2`.
- `./gradlew assembleDebug`: BUILD SUCCESSFUL; APK `frontend/android/app/build/outputs/apk/debug/app-debug.apk` (6.682.937 bytes, 22/12/2026 00:58).
- Trình duyệt: kiểm tra `document.fonts`, bảng `@font-face`, `performance` resource và nội dung trang; không có request Google Fonts.

## 4. Chưa kiểm tra

- Chưa cài APK lên điện thoại Android thật để xem trực tiếp. Ảnh chụp ở trên là từ trình duyệt trên máy tính (web LAN).
- Số liệu ở ảnh 3 đọc trên bản dev; bản build/APK có cùng nguồn font đóng gói (37 file woff2 trong tài nguyên APK).
