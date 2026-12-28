"""Gói script của dự án.

Có file này để `scripts` (thư mục gốc) được nhận là package thường, thay vì
bị gói `scripts` lạ trong `site-packages` che mất. Nhờ vậy
`import scripts.evaluate_constraints` trỏ đúng file trong repo.
"""
