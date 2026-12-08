# False Positive Regression (TASK 03)

## 11 case bắt buộc

| ID | Trước (TASK 02 audit) | Sau (TASK 03) | Đúng target? | Kết luận |
|---:|---|---|---:|---|
| 3162 | SOLVED `coordinate_shoelace_area` = 9 | SOLVED + VERIFIED = 9 | Có | Giữ nguyên (đúng) |
| 3234 | SOLVED `coordinate_shoelace_area` = 12 | SOLVED + VERIFIED = 12 | Có | Giữ nguyên (đúng) |
| 3276 | SOLVED `polygon_interior_angle_sum` = 720° | SOLVED + VERIFIED = 720° | Có | Giữ nguyên (đúng) |
| 3071 | SOLVED sai `cylinder_volume` = 4*pi | UNSUPPORTED (target=height) | Không | Đã chặn false positive |
| 3072 | SOLVED sai `square_area` = 16 | UNSUPPORTED (shaded region) | Không | Đã chặn false positive |
| 3082 | SOLVED sai `regular_polygon_interior_angle` = 135° | UNSUPPORTED (target=length) | Không | Đã chặn false positive |
| 3114 | SOLVED sai `cube_volume` = 8 | UNSUPPORTED (target=volume, hint=pyramid) | Không | Đã chặn false positive |
| 3140 | SOLVED sai `coordinate_shoelace_area` = 15/2 | UNSUPPORTED (target=coordinate) | Không | Đã chặn false positive |
| 3171 | SOLVED sai `circle_area` = 4*pi | UNSUPPORTED (target=area, hint=polygon) | Không | Đã chặn false positive |
| 3242 | SOLVED sai `circle_area` = 100*pi | UNSUPPORTED (inscribed triangle area) | Không | Đã chặn false positive |
| 3381 | SOLVED sai `circle_area` = pi | UNSUPPORTED (shaded region) | Không | Đã chặn false positive |

## Tóm tắt
- False positives đã chặn: **8/8**.
- Protected cases giữ nguyên: **3/3**.
- Solver deterministic trên 100 câu: **3 solved / 3 verified / 0 wrong**.

## Lý do chính được chặn
- Nhầm given fact thành requested target.
- Nhầm object (cylinder/cube/circle) với object thật được hỏi (height/pyramid/triangle/polygon/shaded region).
- Nhầm đại lượng (area vs coordinate vs length/angle).
- Nhận diện "mỗi góc" trong giả thiết thành câu hỏi góc.
