# UI/UX GUIDELINE – MathMind AI

## Nguyên tắc thiết kế
1. **Clarity first**: Người dùng luôn biết mình đang ở đâu, có thể làm gì.
2. **AI-first**: AI là trung tâm, không phải tính năng phụ.
3. **Trust through verification**: Mọi đáp án đều được SymPy kiểm chứng và hiển thị badge.
4. **Progressive disclosure**: Không nhồi nhét quá nhiều thông tin; hiển thị khi cần.
5. **Delight, not distraction**: Animation nhẹ, không làm chậm thao tác.

## Layout Patterns
- **Public pages**: Marketing layout (header + hero + sections + footer).
- **App pages**: Sidebar + topbar + content (MainLayout).
- **Tool pages**: Canvas chiếm tối đa diện tích (Geometry, Graphing).

## Navigation Patterns
- **Sidebar**: Nhóm theo Học tập / Công cụ / Cá nhân / Quản trị (admin).
- **Topbar**: Search + theme toggle + avatar.
- **Active state**: Background primary-50, text primary-700.

## Feedback Patterns
- **Loading**: Spinner + text "Đang suy nghĩ..." cho AI.
- **Success**: Badge xanh "Đã kiểm chứng".
- **Empty state**: Icon + message + CTA.
- **Error**: Banner đỏ nhạt + message rõ ràng.

## Math Rendering
- Display math: centred, scroll ngang nếu dài.
- Inline math: KaTeX inline.
- Font: KaTeX default cho math, Inter cho text.
