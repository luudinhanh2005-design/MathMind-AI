# Target Extraction Report (TASK 03)

## Mục tiêu
Tách **given facts** và **requested target** từ đề hình học, để solver chỉ kích hoạt khi mục tiêu được yêu cầu rõ ràng.

## Thay đổi
- Thêm `ai_engine/geometry/target_extractor.py` (`extract_target()`).
- Mở rộng `ai_engine/geometry/schemas.py` với `TargetExtraction` và `GeometryProblem.target_extraction` (backward-compatible).
- `ai_engine/geometry/parser.py` chỉ gán `problem.targets` từ requested target (mệnh đề hỏi cuối/có động từ yêu cầu), không lấy keyword đại lượng xuất hiện trong giả thiết.

## Quy tắc chính
- Chỉ nhận target từ mệnh đề hỏi/yêu cầu (`tính/tìm/xác định/hỏi/bao nhiêu...`).
- Không suy ra target từ keyword trong giả thiết (vd: "có cùng thể tích..." không phải mục tiêu).
- Phân biệt proof/multi-target/target mơ hồ: hạ `solver_eligible` hoặc trả reason.
- Bỏ qua dimension được cho như dữ kiện (`cạnh 4 cm`, `bán kính 2 cm`) khi câu hỏi yêu cầu đại lượng khác (`diện tích`, `chu vi`, ...).
- Nhận diện target đặc biệt: `angle_sum` ("tổng ... góc"), `coordinate/intersection`, `height/radius/diameter/length/area/volume/perimeter/angle`.

## Kết quả trên 11 case TASK 02

| ID | Requested target | Hint | Solver hành vi mới | Ghi chú |
|---:|---|---|---|---|
| 3162 | area | quadrilateral | SOLVED + VERIFIED (`coordinate_shoelace_area`, 9) | Giữ đúng |
| 3234 | area | triangle | SOLVED + VERIFIED (`coordinate_shoelace_area`, 12) | Giữ đúng |
| 3276 | angle_sum | polygon | SOLVED + VERIFIED (`polygon_interior_angle_sum`, 720 độ) | Giữ đúng |
| 3071 | height/length | cylinder | UNSUPPORTED | Không còn nhầm target thể tích |
| 3072 | area | shaded_region | UNSUPPORTED | Vùng bóng mờ phức tạp, abstain |
| 3082 | length | segment | UNSUPPORTED | Không còn nhầm "mỗi góc" trong giả thiết |
| 3114 | volume | pyramid | UNSUPPORTED | Không dùng cube_volume cho kim tự tháp |
| 3140 | coordinate | quadrilateral | UNSUPPORTED | Không dùng shoelace area cho câu hỏi tọa độ |
| 3171 | area | polygon | UNSUPPORTED | Không dùng circle_area cho lục giác lõm |
| 3242 | diameter/length (asked) | inscribed_triangle | UNSUPPORTED | Không dùng circle_area cho tam giác nội tiếp |
| 3381 | area | shaded_region | UNSUPPORTED | Không dùng circle_area cho vùng bóng |

## Hạn chế
- Rule-based extractor chưa cover mọi biến thể ngôn ngữ tự nhiên.
- Với bài hình ghép/vùng bóng/tối ưu hình học, extractor có thể nhận đúng target nhưng solver vẫn abstain (đúng theo policy an toàn).
- Không suy luận hình từ mô tả phức tạp không có dữ kiện cấu trúc.
