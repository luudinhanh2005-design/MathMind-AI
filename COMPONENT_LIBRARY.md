# COMPONENT LIBRARY – MathMind AI

Xem `frontend/src/components/ui.tsx` và `MainLayout.tsx`.

## Core Components (implemented)
- Button (primary/secondary/ghost/danger, sm/md/lg, loading)
- Card (hover, dark mode)
- Input (text, focus ring)
- Textarea
- Badge (default/success/warning/error/info)
- PageHeader (title/subtitle/action)
- EmptyState (icon/title/description/action)

## Layout Components
- MainLayout: Sidebar + Topbar + Content outlet
  - Sidebar: nav groups (Học tập/Công cụ/Cá nhân/Quản trị), dark mode toggle, user avatar, admin link
  - Topbar: search + theme toggle + avatar
- PublicHeader: inline trong Home/Login/Register

## Planned Components
- Sidebar navigation (done in MainLayout)
- Modal / Dialog
- Toast / Notification
- Skeleton loader
- MathRenderer wrapper (inline in pages currently)
