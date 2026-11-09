# PAGE_DESIGN_SPEC – MathMind AI

## Audit Summary
Xem FRONTEND_AUDIT.md.

## Thiết kế chi tiết trang (prototype hiện tại)

### Landing Page (/)
- **Mục tiêu**: Giới thiệu sản phẩm, thuyết phục đăng ký.
- **Layout**: Full-width marketing; hero split (text + AI demo card); features grid; how it works; footer.
- **Components**: Sigma logo, CTA buttons, feature cards, step indicators.
- **Responsive**: Stack on mobile, 2-col on desktop.

### Login / Register
- **Layout**: Split-screen (brand panel trái, form panel phải).
- **Elements**: Logo, slogan, form (username/email/password), show/hide password, error banner, CTA.
- **Responsive**: Form full-width on mobile.

### AI Tutor (/solve)
- **Layout**: Sidebar lịch sử (trái) + Main chat (phải) + Mode pills (trên) + Input (dưới).
- **Welcome state**: Logo AI + 4 prompt suggestions.
- **Chat messages**: Bubble trái (AI) / phải (user); AI message có verification badge; copy button.
- **Input**: Rounded-2xl input + send button.
- **Mode selector**: Pills (Học/Giải/Gợi ý/Tự giải/Kiểm tra/Thử thách).

### Math Solver
- **Hiện tại**: Dùng chung với AI Tutor (/solve).
- **Trạng thái**: Chưa tách riêng.

### Geometry Studio (/geometry)
- **Layout**: 2 cột: panel mô tả + canvas SVG tương tác.
- **Canvas**: Grid, axes, draggable points A/B/C, add/remove/clear points, polygon fill.

### Graphing Calculator (/graphing)
- **Layout**: 3 cột: controls (trái) + graph canvas (phải).
- **Canvas**: SVG với grid, axes, multiple functions, zoom/pan.

### Practice (/practice)
- **Layout**: Grid 1/3 controls (topic/difficulty/type) + 2/3 question area.
- **Question card**: Prompt + textarea + submit + feedback + stats.
- **History**: List attempts dưới cùng.

### Learning Analytics (/analytics)
- **Layout**: Cards (total/correct/accuracy/streak) + progress bars + 30-day timeline.

### Courses (/courses)
- **Layout**: Sidebar course list + main content (course detail / lesson view).

### Formula Library (/formulas)
- **Layout**: Search bar + category pills + cards grid with KaTeX formulas.

## Những trang chưa thiết kế lại chi tiết
- Chat (Lịch sử) – dùng layout đơn giản, cần improve.
- VisionOCR – cần redesign.
- ErrorDetection – cần redesign.
- AdminDashboard – cần redesign.
