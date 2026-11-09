# DESIGN SYSTEM – MathMind AI

## 1. Brand Identity

- **Name**: MathMind AI
- **Tagline**: Think Better. Learn Smarter. Master Mathematics.
- **Positioning**: AI-powered personalized mathematics learning platform.
- **Personality**: Intelligent, Trustworthy, Educational, Innovative, Friendly, Professional.

## 2. Color Palette

### Primary (Indigo / Royal Blue)
```
--color-primary-50:  #eef2ff
--color-primary-100: #e0e7ff
--color-primary-200: #c7d2fe
--color-primary-300: #a5b4fc
--color-primary-400: #818cf8
--color-primary-500: #6366f1  /* indigo-500 */
--color-primary-600: #4f46e5  /* indigo-600 - primary */
--color-primary-700: #4338ca
--color-primary-800: #3730a3
--color-primary-900: #312e81
```

### Secondary (Violet / Purple)
```
--color-secondary-400: #a78bfa
--color-secondary-500: #8b5cf6
--color-secondary-600: #7c3aed
--color-secondary-700: #6d28d9
```

### Neutrals (Slate)
```
--color-slate-50:  #f8fafc
--color-slate-100: #f1f5f9
--color-slate-200: #e2e8f0
--color-slate-300: #cbd5e1
--color-slate-400: #94a3b8
--color-slate-500: #64748b
--color-slate-600: #475569
--color-slate-700: #334155
--color-slate-800: #1e293b
--color-slate-900: #0f172a
```

### Semantic
```
--color-success: #22c55e  /* green-500 */
--color-success-bg: #f0fdf4
--color-warning: #f59e0b  /* amber-500 */
--color-warning-bg: #fffbeb
--color-error: #ef4444    /* red-500 */
--color-error-bg: #fef2f2
--color-info: #3b82f6     /* blue-500 */
--color-info-bg: #eff6ff
```

### Dark Mode
```
--color-bg: #0f172a        /* slate-900 */
--color-surface: #1e293b   /* slate-800 */
--color-surface-2: #334155 /* slate-700 */
--color-border: #334155
--color-text: #f1f5f9      /* slate-100 */
--color-text-secondary: #94a3b8
```

## 3. Typography

### Font Family
- **Primary**: `Inter`, `Be Vietnam Pro`, system-ui, sans-serif
- **Mono**: `JetBrains Mono`, `Consolas`, monospace
- **Math**: KaTeX default (KaTeX_Main)

### Scale (rem base 16px)
```
--text-xs:   0.75rem (12px)   / line-height 1.4
--text-sm:   0.875rem (14px)  / line-height 1.5
--text-base: 1rem (16px)      / line-height 1.6
--text-lg:   1.125rem (18px)  / line-height 1.6
--text-xl:   1.25rem (20px)   / line-height 1.5
--text-2xl:  1.5rem (24px)    / line-height 1.4
--text-3xl:  1.875rem (30px)  / line-height 1.3
--text-4xl:  2.25rem (36px)   / line-height 1.2
--text-5xl:  3rem (48px)      / line-height 1.1
```

### Weights
- Regular: 400
- Medium: 500
- Semibold: 600
- Bold: 700

## 4. Spacing Scale (4px base)
```
0, 1, 2, 3, 4, 5, 6, 8, 10, 12, 16, 20, 24, 32, 40, 48, 56, 64
```

## 5. Border Radius
```
--radius-sm: 6px
--radius-md: 8px
--radius-lg: 12px
--radius-xl: 16px
--radius-2xl: 20px
--radius-full: 9999px
```

## 6. Shadows
```
--shadow-sm: 0 1px 2px rgba(15, 23, 42, 0.05)
--shadow-md: 0 4px 6px -1px rgba(15, 23, 42, 0.07), 0 2px 4px -2px rgba(15, 23, 42, 0.05)
--shadow-lg: 0 10px 15px -3px rgba(15, 23, 42, 0.08), 0 4px 6px -4px rgba(15, 23, 42, 0.05)
--shadow-xl: 0 20px 25px -5px rgba(15, 23, 42, 0.1), 0 8px 10px -6px rgba(15, 23, 42, 0.05)
--shadow-glow: 0 0 20px rgba(99, 102, 241, 0.15)
```

## 7. Component Tokens

### Buttons
```
Primary:   bg-primary-600 text-white hover:bg-primary-700 shadow-sm
Secondary: bg-white text-slate-700 border border-slate-200 hover:bg-slate-50 (light)
           bg-slate-800 text-slate-100 border border-slate-700 hover:bg-slate-700 (dark)
Ghost:     text-slate-600 hover:bg-slate-100 (light) / text-slate-300 hover:bg-slate-800 (dark)
Danger:    bg-red-600 text-white hover:bg-red-700
```

### Cards
```
Light:  bg-white border border-slate-200 rounded-xl shadow-sm
Dark:   bg-slate-800 border border-slate-700 rounded-xl shadow-sm
Hover:  shadow-md transition-shadow
```

### Inputs
```
Light:  bg-white border border-slate-300 rounded-lg px-4 py-2.5
        focus:ring-2 focus:ring-primary-500 focus:border-primary-500
Dark:   bg-slate-800 border border-slate-700 text-slate-100
```

## 8. Layout

### Sidebar (Desktop)
- Width: 260px (expanded) / 72px (collapsed)
- Background: white / slate-900 (dark)
- Sections: Học tập / Công cụ / Cá nhân / Quản trị (admin only)
- Icons: Lucide React

### Topbar
- Height: 64px
- Search + Notifications + Theme Toggle + Avatar
- Sticky top

### Content Area
- Max width: 1400px
- Padding: 24px (desktop) / 16px (mobile)

## 9. Breakpoints
```
sm: 640px
md: 768px
lg: 1024px
xL: 1280px
2xl: 1536px
```

## 10. Transitions
```
--transition-fast: 150ms ease
--transition-base: 250ms ease
--transition-slow: 350ms ease
```

## 11. Z-Index Scale
```
10: dropdown
20: sticky header
30: fixed nav
40: modal overlay
50: modal
60: toast
```
