# FRONTEND AUDIT – MathMind AI

## 1. Tổng quan

Dự án có **React + TypeScript + Vite + Tailwind CSS + KaTeX + mathjs**. Đây là nền tảng tốt để phát triển thành EdTech SaaS. Tuy nhiên giao diện hiện tại ở mức "prototype chức năng", chưa đạt chất lượng thương mại.

## 2. Tech Stack hiện tại

| Lớp | Công nghệ | Trạng thái |
|-----|-----------|------------|
| Framework | React 18 + TypeScript | ✅ Ổn định |
| Build tool | Vite 8 (rolldown) | ✅ Ổn định |
| Routing | react-router-dom v6 | ✅ Ổn định |
| Styling | Tailwind CSS v3.4 + PostCSS | ✅ Ổn định |
| Math rendering | react-katex + katex | ✅ Ổn định |
| Function evaluation | mathjs | ✅ Ổn định |
| HTTP client | axios | ✅ Ổn định |
| Icons | Không có (dùng text/emoji) | ⚠️ Cần bổ sung Lucide React |
| Charts | Không có | ⚠️ Cần bổ sung Recharts hoặc tự vẽ |
| State management | React Context (APIContext) | ⚠️ Cần tách AuthContext |
| Dark mode | Chưa có | ❌ Cần bổ sung |
| Design system | Chưa có | ❌ Cần xây dựng |

## 3. Cấu trúc thư mục

```
frontend/
├── src/
│   ├── App.tsx           # Router chính
│   ├── main.tsx          # Entry point, bao APIProvider
│   ├── index.css         # Tailwind base + body styles
│   ├── App.css           # Không sử dụng (orphan)
│   ├── types.d.ts        # Type declarations cho CSS/KaTeX
│   ├── components/
│   │   ├── Navbar.tsx    # Thanh điều hướng (top navbar, không sidebar)
│   │   └── ProtectedRoute.tsx
│   ├── context/
│   │   └── APIContext.tsx  # Quản lý token + baseUrl
│   ├── pages/            # 16 trang
│   ├── services/
│   │   └── api.ts        # Axios instance wrapper
│   └── assets/           # hero.png, react.svg, vite.svg
├── index.html
├── package.json
├── tailwind.config.js
├── postcss.config.js
└── vite.config.ts
```

## 4. Đánh giá chi tiết

### 4.1. Routing & Navigation
- **Hiện trạng**: Top navbar ngang với các link: Trang chủ, Giải toán, Lịch sử, Luyện tập, Hình học 2D, Đọc ảnh, Đồ thị, Tiến độ, Sửa lỗi, Khóa học, Công thức.
- **Vấn đề**: Quá nhiều link trong navbar, không có sidebar, không có nhóm chức năng, không có icon.
- **Cần cải thiện**: Chuyển sang **sidebar** + topbar; nhóm theo: Học tập / Công cụ / Cá nhân / Quản trị.

### 4.2. Layout System
- **Hiện trạng**: Mỗi trang tự tạo layout riêng (`max-w-* mx-auto py-6`).
- **Vấn đề**: Không nhất quán, không có sidebar, không có topbar, không có vùng hiển thị trạng thái (loading/empty/error).
- **Cần cải thiện**: Tạo `MainLayout` (sidebar + topbar + content), `PublicLayout` (header + footer).

### 4.3. Design System
- **Hiện trạng**: Không có.
- **Vấn đề**: Màu sắc tự chọn (indigo chủ đạo), spacing tự do, border-radius tùy tiện (rounded, rounded-lg, rounded-md), shadow không thống nhất.
- **Cần cải thiện**: Tạo CSS variables + Tailwind tokens cho color, typography, radius, shadow, spacing.

### 4.4. Component Reusability
- **Hiện trạng**: Mỗi trang tự viết form, card, button.
- **Vấn đề**: Code lặp lại (button `bg-indigo-600...`, card `bg-white p-6 rounded-lg shadow border...`), không có component dùng chung.
- **Cần cải thiện**: Tạo `ui/Button.tsx`, `ui/Card.tsx`, `ui/Input.tsx`, `ui/Badge.tsx`, `ui/PageHeader.tsx`, v.v.

### 4.5. Dark Mode
- **Hiện trạng**: Không hỗ trợ.
- **Cần cải thiện**: CSS variables + class-based dark mode trên `<html>`.

### 4.6. Typography
- **Hiện trạng**: Font mặc định system-ui, không có font Việt hỗ trợ tốt.
- **Cần cải thiện**: Inter (hoặc Be Vietnam Pro) qua Google Fonts, hỗ trợ tiếng Việt.

### 4.7. Math Rendering
- **Hiện trạng**: KaTeX + react-katex, có render inline/display nhưng không có overflow-x cho biểu thức dài.
- **Cần cải thiện**: Thêm `.math-wrapper { overflow-x: auto; }`, scroll ngang cho công thức dài.

### 4.8. Responsive
- **Hiện trạng**: Có một số `md:`, `lg:` nhưng chưa test kỹ, không có sidebar thu gọn, không có mobile drawer.
- **Cần cải thiện**: Mobile-first, sidebar drawer trên mobile, bottom nav hoặc hamburger.

### 4.9. Accessibility
- **Hiện trạng**: Không có ARIA labels, focus rings sơ sài, không có skip-to-content.
- **Cần cải thiện**: Focus visible, aria-labels, semantic HTML, keyboard nav.

### 4.10. Performance
- **Hiện trạng**: Bundle 1.2MB (warning >500kB), toàn bộ import trong một chunk.
- **Cần cải thiện**: Code splitting theo route (`React.lazy`), lazy load pages.

### 4.11. Assets
- **Hiện trạng**: Có `hero.png` (có vẻ là ảnh hero), `react.svg`, `vite.svg` (không dùng).
- **Cần cải thiện**: Sử dụng `hero.png` cho landing/AI Tutor preview, xóa icon không dùng.

## 5. Những phần giữ được

- React + TypeScript + Vite + Tailwind stack
- KaTeX/mathjs integration
- APIContext + axios service
- ProtectedRoute pattern
- Routing structure (16 trang)
- Backend API integration (solve, verify, chat, practice, gamification, analytics, courses, admin)

## 6. Những phần cần làm lại/cải tiến

- Navigation: từ navbar ngang → sidebar + topbar
- Design tokens: tạo từ đầu
- Layout: tạo MainLayout + PublicLayout
- Components: tạo từ đầu
- Dark mode: thêm mới
- Pages: refactor toàn bộ theo design system
- Assets: tối ưu, xóa unused

## 7. Rủi ro

- Thời gian: refactor toàn bộ frontend 16 trang là khối lượng lớn.
- Không thay đổi backend/database/API theo yêu cầu.
- Không xóa chức năng hiện có — chỉ cải thiện UI/UX.

## 8. Ước lượng

- Audit + Design System: 1 buổi
- Prototype (12 trang chính): 2-3 buổi
- Full implementation: 5-7 buổi
