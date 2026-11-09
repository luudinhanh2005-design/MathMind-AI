# RESPONSIVE DESIGN – MathMind AI

## Breakpoints
- sm: 640px
- md: 768px
- lg: 1024px
- xl: 1280px
- 2xl: 1536px

## Layout Behavior
### Desktop (≥1024px)
- Sidebar 260px fixed
- Topbar 64px
- Content padding 24px

### Tablet (768–1023px)
- Sidebar ẩn (hoặc icon-only 72px)
- Content padding 16px
- Grid collapse to 2 columns

### Mobile (<768px)
- Sidebar → drawer (off-canvas) + hamburger
- Topbar giữ search icon
- Chat input full width
- Math display: overflow-x auto, font size nhỏ hơn

## Component Responsive Rules
- Buttons: tăng padding trên mobile cho dễ bấm
- Cards: full width stack
- Charts: aspect-ratio responsive, không fix width pixel
- Forms: label top, input full width
- Canvas: touch pan/zoom support
- Navbar: collapse vào hamburger

## Current Status
- MainLayout: prototype drawer works, needs refinement
- Landing/Login/Register: responsive
- AI Tutor: responsive (chat area adjusts)
- Other pages: functional but need mobile polish
