# INTERACTION SPEC – MathMind AI

## States
- Default, Hover, Focus, Active, Disabled, Loading, Success, Error, Empty

## Transitions
- Button hover: 150ms ease
- Card hover: 250ms ease, shadow-md
- Modal enter: 200ms ease-out
- Toast enter: 250ms ease, slide-up
- Sidebar toggle: 300ms cubic-bezier(0.4, 0, 0.2, 1)

## AI Chat Interaction
- User gửi → hiện ngay message + input clear ngay
- Assistant "Đang suy nghĩ..." với spinner
- AI response hiện với fade-in
- Verification badge xuất hiện cùng message
- Copy button feedback: checkmark 1.5s

## Geometry Canvas
- Point drag: mousedown/mousemove/mouseup
- Zoom: wheel
- Pan: drag background

## Graphing Calculator
- Add/Remove function: instant
- Zoom buttons: +/-/reset
- Pan: drag

## Accessibility
- Focus visible: ring-2 ring-primary-500
- Keyboard navigation: Tab through interactive elements
- Prefers-reduced-motion: respects media query
- Color contrast: WCAG AA
