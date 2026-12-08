# 17 — Error Analysis (TASK 07.2)

## 1. Scope
- Run chính thức: `task06_trace_norag_nocache_20261208` (100 câu, PASS 36 / FAIL 59 / UNPARSEABLE 5).
- Phân tích: **64 câu** non-PASS (toàn bộ FAIL + UNPARSEABLE).
- Nguồn: `predictions.csv` + `geometry_trace` + `rag_eval_geometry.csv`.
- Không thay đổi model/prompt/evaluator/reference/dataset/solver.

## 2. Phương pháp
Với mỗi câu: đọc question, reference, model output, extracted answer, evaluator detail, trace solver. Xác định **bước sai đầu tiên** trong lời giải (không chỉ nhìn đáp án cuối). Gán `primary_error` / `secondary_error` theo taxonomy A–H. Nếu thiếu bằng chứng (đặc biệt câu diagram không có ảnh render), giữ nhãn thận trọng và đặt confidence MEDIUM.

## 3. Kết quả tổng hợp

| Nhóm chính (primary) | Số câu | %/64 | Nhận xét |
|---|---:|---:|---|
| E. Geometry | 42 | 65.6% | Lỗi quan hệ hình học/đọc hình/công thức hình; chiếm đa số |
| C. Mathematical Reasoning | 7 | 10.9% | Suy luận sai, chiến lược sai, thiếu trường hợp |
| B. Mathematical Knowledge | 6 | 9.4% | Định lý/công thức sai (trung tuyến, trọng tâm, Heron/nón cụt...) |
| D. Calculation | 5 | 7.8% | Số học/đại số đơn lẻ nhưng làm hỏng đáp án |
| A. Question Understanding | 2 | 3.1% | Hiểu sai mục tiêu/điều kiện |
| H. System/Infrastructure | 2 | 3.1% | Evaluator false negative do chuẩn hoá `%` |
| F/G | 0 | 0% | Không xuất hiện trong 64 câu này |

- Model-side: **62/64**. System-side: **2/64** (`3005`, `3434`).
- Diagram-dependent: **29/64**. Confidence HIGH: **33**, MEDIUM: **31**, LOW: **0**, UNKNOWN primary: **0**.

## 4. Pattern bước sai đầu tiên (phổ biến nhất)

1. **Đọc sai hình/quan hệ hình học từ diagram** (ví dụ `3037,3058,3172,3211,3243,3278,3345,3367,3072,3158,...`): model tự gán số đo/quan hệ không có trong text hoặc đọc sai cấu hình.
2. **Nhầm định lý/tính chất đặc biệt**: trực tâm vs tâm ngoại tiếp (`3148`), trọng tâm vs tâm ngoại tiếp (`3188`), trung tuyến tam giác vuông (`3035`), đường phân giác (`3366`), quan hệ góc trực tâm (`3259`).
3. **Sai công thức hình học/khối**: nón cụt (`3046`, `3190`), diện tích/chiều cao (`3111`, `3114`, `3249`), Euler đa diện (`3083`).
4. **Suy luận/chiến lược sai**: chọn mô hình sai (sector→hình chóp `2996`, hình cầu ngoại tiếp sai `3248`), bỏ sót trường hợp (`3153`, `3418`, `3372`), vi phạm điều kiện (`3258`).
5. **Số học/đại số cục bộ**: `3019` chia 1000/400, `3275` giải y sai, `3082` mất nhân tử 2000, `3081` tỷ lệ bán kính sai.
6. **Hệ thống đánh giá**: `3005`, `3434` đúng toán nhưng FAIL do `%`.

## 5. Phân biệt lỗi model vs lỗi hệ thống

| Loại | IDs | Ghi chú |
|---|---|---|
| Model reasoning/knowledge/geometry/calculation | 62 câu còn lại | Nguyên nhân chính nằm ở lời giải model |
| Evaluator false negative | `3005`, `3434` | Prediction đúng (`75%`, `50%`), reference cùng giá trị nhưng khác biểu diễn; evaluator chuẩn hoá `%` sai thang |
| Solver limitation (không phải nguyên nhân FAIL trực tiếp) | nhiều câu có `solver_status=UNSUPPORTED` | Solver không cứu được vì chưa hỗ trợ subtype/target; không gán là nguyên nhân model sai |
| Không đủ bằng chứng hình ảnh | các câu diagram | Ghi confidence MEDIUM, không suy diễn chi tiết hình |

## 6. Bảng phân tích từng câu (64/64)

| ID | Level | Verdict | Primary | Secondary | First error step | Conf |

|---:|---|---|---|---|---|---|

| 2960 | Level 4 | FAIL | incorrect_geometric_relation | invalid_assumption | Giß║ú ─æß╗ïnh ABDE l├á h├¼nh b├¼nh h├ánh v├á diß╗çn t├¡ch bß║▒ng nß╗¡a tam gi├íc | MEDIUM |

| 2965 | Level 5 | FAIL | incorrect_geometric_relation | arithmetic_error | Dß╗▒ng sai tiß║┐p tuyß║┐n tß╗½ C v├á tam gi├íc ─æß╗ông dß║íng | MEDIUM |

| 2996 | Level 4 | FAIL | wrong_strategy | incorrect_geometric_relation | Biß║┐n b├ái to├ín cß║»t 3 phß║ºn th├ánh h├¼nh ch├│p tam gi├íc ─æß╗üu thay v├¼ h├¼nh n├│n | HIGH |

| 2998 | Level 5 | FAIL | incorrect_geometric_relation | algebraic_manipulation_error | Viß║┐t PA┬▓=PD┬▓+DE┬▓ (sai, phß║úi PD┬▓+AD┬▓) | MEDIUM |

| 3005 | Level 2 | FAIL | evaluator_issue | wrong_answer_format | Kh├┤ng c├│ lß╗ùi model; evaluator chuß║⌐n ho├í '75%' th├ánh 0.75 | HIGH |

| 3013 | Level 5 | FAIL | incorrect_geometric_relation | arithmetic_error | Cß╗Öng nß╗¡a h├¼nh tr├▓n vß╗¢i tam gi├íc sai (lß║Ñy 8╧Ç+9/4) | MEDIUM |

| 3019 | Level 3 | FAIL | arithmetic_error | none | Chia 1000 cho 400 thay v├¼ 100├ù40=4000 | HIGH |

| 3021 | Level 4 | FAIL | incorrect_geometric_relation | diagram_perception_error | Giß║ú ─æß╗ïnh GC = AC/2 dß║½n tß╗¢i mß╗ùi phß║ºn bß║▒ng nß╗¡a | MEDIUM |

| 3035 | Level 3 | FAIL | wrong_theorem_application | arithmetic_error | D├╣ng Pythagoras cho CD=ΓêÜ(AD┬▓+AC┬▓) thay v├¼ trung tuyß║┐n = nß╗¡a cß║ính huyß╗ün | HIGH |

| 3037 | Level 1 | FAIL | diagram_perception_error | incorrect_geometric_relation | X├íc ─æß╗ïnh sai ph├⌐p quay ├ính xß║í h├¼nh tß╗æi sang h├¼nh s├íng (chß╗ìn 90┬░ thay v├¼ 180┬░) | MEDIUM |

| 3046 | Level 4 | FAIL | wrong_formula | incorrect_geometric_relation | D├╣ng c├┤ng thß╗⌐c h├¼nh ch├│p/n├│n vß╗¢i b├ín k├¡nh sai, kh├┤ng d├╣ng c├┤ng thß╗⌐c n├│n cß╗Ñt | HIGH |

| 3053 | Level 2 | FAIL | incorrect_geometric_relation | wrong_formula | ─Éß╗ông nhß║Ñt cung bß╗ï loß║íi vß╗¢i chu vi ─æ├íy v├á trß╗½ 8 sai | HIGH |

| 3058 | Level 1 | FAIL | diagram_perception_error | incorrect_geometric_relation | ─Éß╗ìc sai vai tr├▓ cß╗ºa r trong h├¼nh (d├╣ng r nh╞░ cß║ính/─æ╞░ß╗¥ng cao thay v├¼ b├ín k├¡nh nß╗Öi tiß║┐p) | MEDIUM |

| 3060 | Level 5 | FAIL | incorrect_geometric_relation | arithmetic_error | D├╣ng tß╗╖ lß╗ç diß╗çn t├¡ch 1/3 thay v├¼ 1/9 cho tam gi├íc ─æß╗ông dß║íng | MEDIUM |

| 3072 | Level 2 | FAIL | diagram_perception_error | incorrect_geometric_relation | X├íc ─æß╗ïnh sai v├╣ng b├│ng v├á c├íc h├¼nh vu├┤ng lß╗ông nhau | MEDIUM |

| 3078 | Level 2 | FAIL | incorrect_geometric_relation | invalid_assumption | Dß╗▒ng sai vß╗ï tr├¡ nß║┐p gß║Ñp/─æiß╗âm chß║ím trung ─æiß╗âm | MEDIUM |

| 3081 | Level 2 | FAIL | arithmetic_error | incorrect_length_relation | T├¡nh tß╗╖ lß╗ç thß╗â t├¡ch sai (d├╣ng b├ín k├¡nh 1/6 v├á 2 thay v├¼ 1 v├á 6) | HIGH |

| 3082 | Level 5 | FAIL | algebraic_manipulation_error | wrong_answer_format | Giß║úi xΓêÜ2=2000-2x sai, l├ám mß║Ñt nh├ón tß╗¡ 2000 | HIGH |

| 3083 | Level 2 | FAIL | wrong_formula | arithmetic_error | ├üp dß╗Ñng c├┤ng thß╗⌐c 2n sai v├á t├¡nh ra 9 | HIGH |

| 3104 | Level 3 | UNPARSEABLE | coordinate_geometry_error | algebraic_manipulation_error | Lß║¡p sai vector DC v├á giß║úi hß╗ç thiß║┐u ß║⌐n y | HIGH |

| 3111 | Level 1 | FAIL | incorrect_condition_interpretation | area_volume_formula_error | Bß╗Å qua ─æiß╗üu kiß╗çn 'kh├┤ng c├│ nß║»p' | HIGH |

| 3114 | Level 3 | UNPARSEABLE | incorrect_geometric_relation | none | Lß║Ñy chiß╗üu cao = AO+VO = 2ΓêÜ2 thay v├¼ khoß║úng c├ích tß╗½ t├óm ─æß║┐n mß║╖t = 1 | HIGH |

| 3130 | Level 5 | FAIL | incorrect_geometric_relation | arithmetic_error | X├íc ─æß╗ïnh sai g├│c ß╗ƒ t├óm v├á diß╗çn t├¡ch sector | MEDIUM |

| 3140 | Level 5 | UNPARSEABLE | coordinate_geometry_error | wrong_answer_format | ─Éß║╖t E=(e,0) tr├¬n CD d├╣ CD kh├┤ng nß║▒m tr├¬n trß╗Ñc x | HIGH |

| 3148 | Level 3 | FAIL | wrong_theorem | incorrect_angle_relation | Nhß║ºm giao ba ─æ╞░ß╗¥ng cao l├á t├óm ─æ╞░ß╗¥ng tr├▓n ngoß║íi tiß║┐p | HIGH |

| 3153 | Level 5 | FAIL | incorrect_reasoning_chain | missing_intermediate_step | Chß╗ë x├⌐t mß╗Öt cß║Ñu h├¼nh, bß╗Å s├│t c├íc cß║╖p ─æß╗ënh c├▓n lß║íi | HIGH |

| 3158 | Level 3 | FAIL | diagram_perception_error | incorrect_geometric_relation | Ph├ón r├ú polygon th├ánh 6 h├¼nh chß╗» nhß║¡t sai v├á nh├ón 3├ù400 | MEDIUM |

| 3169 | Level 2 | FAIL | diagram_perception_error | incorrect_geometric_relation | Giß║ú ─æß╗ïnh EFGH c├│ cß║ính song song v├á bß║▒ng 8 | MEDIUM |

| 3171 | Level 5 | FAIL | incorrect_geometric_relation | arithmetic_error | Coi c├íc tam gi├íc vu├┤ng vß╗¢i cß║ính 2,4 v├á t├¡nh tß╗òng 4 tam gi├íc | MEDIUM |

| 3172 | Level 1 | FAIL | incorrect_angle_relation | diagram_perception_error | Giß║ú ─æß╗ïnh hai g├│c 2x v├á 3x b├╣ nhau th├ánh 180┬░ | MEDIUM |

| 3188 | Level 4 | FAIL | wrong_theorem | incorrect_length_relation | Nhß║ºm trß╗ìng t├óm P vß╗¢i t├óm ─æ╞░ß╗¥ng tr├▓n ngoß║íi tiß║┐p, CP=AB/2 | HIGH |

| 3190 | Level 5 | FAIL | wrong_formula | incorrect_geometric_relation | Suy ra c├┤ng thß╗⌐c sai 'nß╗¡a b├¼nh ph╞░╞íng chiß╗üu cao nghi├¬ng', bß╗Å ╧Ç | HIGH |

| 3194 | Level 3 | FAIL | diagram_perception_error | arithmetic_error | Cß╗Öng sai c├íc cß║ính ─æ├ú ─æß╗ìc tß╗½ h├¼nh | MEDIUM |

| 3199 | Level 4 | FAIL | incorrect_geometric_relation | arithmetic_error | ─Éß║┐m sai sß╗æ cung v├á ─æoß║ín thß║│ng (2 cung 20╧Ç, 2 ─æoß║ín 40) | MEDIUM |

| 3210 | Level 4 | FAIL | diagram_perception_error | incorrect_geometric_relation | G├ín sai b├ín k├¡nh cho c├íc nß╗¡a ─æ╞░ß╗¥ng tr├▓n | MEDIUM |

| 3211 | Level 1 | FAIL | diagram_perception_error | none | ─Éß╗ìc b├ín k├¡nh l├á 2 thay v├¼ 5 | HIGH |

| 3218 | Level 4 | FAIL | wrong_formula | invalid_inference | D├╣ng quan hß╗ç ─æß╗ông dß║íng/tam gi├íc bß║▒ng nhau sai ─æß╗â suy ra BI=6 | HIGH |

| 3243 | Level 1 | FAIL | incorrect_geometric_relation | invalid_inference | T├¡nh g├│c CAX = (180-60)/2 = 60┬░ thay v├¼ d├╣ng g├│c ngo├ái tß║íi C | MEDIUM |

| 3248 | Level 5 | FAIL | wrong_strategy | invalid_inference | ├üp dß╗Ñng AM-GM tuß╗│ tiß╗çn, kh├┤ng d├╣ng quan hß╗ç h├¼nh trß╗Ñ ngoß║íi tiß║┐p cß║ºu | HIGH |

| 3249 | Level 3 | FAIL | arithmetic_error | area_volume_formula_error | Bß╗Å hai mß║╖t 10├ù12 khi t├¡nh diß╗çn t├¡ch | HIGH |

| 3251 | Level 5 | FAIL | incorrect_geometric_relation | arithmetic_error | Cho rß║▒ng phß║ºn cß║»t v├á phß║ºn ch├¿n triß╗çt ti├¬u diß╗çn t├¡ch | MEDIUM |

| 3258 | Level 5 | FAIL | invalid_inference | missing_intermediate_step | Liß╗çt k├¬ cß║ú bß╗Ö ba vi phß║ím bß║Ñt ─æß║│ng thß╗⌐c tam gi├íc (2,2,4) | HIGH |

| 3259 | Level 4 | FAIL | incorrect_angle_relation | wrong_theorem_application | Trß╗½ tß╗òng 4 g├│c trong tß╗⌐ gi├íc kh├┤ng ─æ├║ng cß║Ñu h├¼nh | HIGH |

| 3268 | Level 3 | UNPARSEABLE | wrong_strategy | wrong_answer_format | Kh├┤ng x├íc ─æß╗ïnh tß╗╖ sß╗æ ─æß╗ông dß║íng, chß╗ë viß║┐t k├╜ hiß╗çu [ACD]/[ACB] | HIGH |

| 3275 | Level 5 | FAIL | arithmetic_error | none | Giß║úi (y-3)┬▓-y┬▓=3 ra y=2 thay v├¼ y=1 | HIGH |

| 3278 | Level 1 | FAIL | diagram_perception_error | incorrect_geometric_relation | G├ín sai cß║╖p cß║ính bß║▒ng nhau (AC=BC thay v├¼ cß║╖p cß║ính ─æ├íy ─æ├║ng) | MEDIUM |

| 3313 | Level 3 | FAIL | incorrect_geometric_relation | coordinate_geometry_error | Giß║ú ─æß╗ïnh tiß║┐p tuyß║┐n chung l├á ─æ╞░ß╗¥ng thß║│ng ─æß╗⌐ng | MEDIUM |

| 3323 | Level 2 | FAIL | incorrect_geometric_relation | arithmetic_error | T├¡nh sai b├ín k├¡nh v├▓ng tr├▓n lß╗¢n v├á v├╣ng b├│ng | MEDIUM |

| 3330 | Level 5 | FAIL | incorrect_geometric_relation | wrong_theorem_application | Cho ΓêáDFE=ΓêáDEF=90┬░ kh├┤ng c├│ c─ân cß╗⌐ | HIGH |

| 3337 | Level 3 | UNPARSEABLE | incorrect_geometric_relation | arithmetic_error | ─Éß║╖t sin R = RS/ST v├á t├¡nh RT=3 sai | HIGH |

| 3345 | Level 1 | FAIL | diagram_perception_error | invalid_inference | ─Éß╗ìc sai g├│c ABC=160┬░ v├á giß║ú ─æß╗ïnh tam gi├íc c├ón | MEDIUM |

| 3362 | Level 5 | FAIL | incorrect_geometric_relation | arithmetic_error | D├╣ng DE (kh├┤ng vu├┤ng g├│c vß╗¢i EC) l├ám ─æ╞░ß╗¥ng cao v├á t├¡nh DE sai (18/5 thay v├¼ 3) | HIGH |

| 3366 | Level 4 | FAIL | wrong_theorem_application | arithmetic_error | D├╣ng Pythagoras AD┬▓=AB┬▓-BD┬▓ d├╣ D kh├┤ng phß║úi ch├ón ─æ╞░ß╗¥ng cao | HIGH |

| 3367 | Level 1 | FAIL | incorrect_geometric_relation | area_volume_formula_error | Viß║┐t sai biß╗âu thß╗⌐c diß╗çn t├¡ch v├╣ng b├│ng (nß╗¡a ─æ╞░ß╗¥ng tr├▓n trß╗½ phß║ºn bß╗ï b├│ng) | MEDIUM |

| 3372 | Level 5 | FAIL | invalid_inference | incorrect_condition_interpretation | Coi khoß║úng [720,990) c├│ 2 nghiß╗çm thay v├¼ 1 | HIGH |

| 3375 | Level 5 | FAIL | incorrect_geometric_relation | arithmetic_error | G├ín sai GH, HA v├á bß╗Å qua ─æiß╗üu kiß╗çn kh├⌐p k├¡n | MEDIUM |

| 3381 | Level 2 | FAIL | diagram_perception_error | incorrect_geometric_relation | ─Éß╗ìc sai k├¡ch th╞░ß╗¢c h├¼nh chß╗» nhß║¡t (d├╣ng 2├ù2 thay v├¼ 4├ù2) | MEDIUM |

| 3397 | Level 4 | FAIL | incorrect_geometric_relation | arithmetic_error | T├¡nh PE=ΓêÜ(PA┬▓+PB┬▓)=5 sai v├¼ PAB vu├┤ng tß║íi P, PE l├á ─æ╞░ß╗¥ng cao | MEDIUM |

| 3407 | Level 4 | FAIL | incorrect_geometric_relation | arithmetic_error | Giß║ú ─æß╗ïnh cß║ính BFDE = s/2 ΓåÆ diß╗çn t├¡ch 1/4 | MEDIUM |

| 3416 | Level 3 | FAIL | incorrect_target_extraction | none | T├¡nh ─æ├║ng 72┬░ nh╞░ng trß║ú lß╗¥i 360┬░ (g├│c ─æß║ºy ─æß╗º) | HIGH |

| 3418 | Level 5 | FAIL | invalid_inference | incorrect_condition_interpretation | Kß║┐t luß║¡n sß╗æ d╞░╞íng nhß╗Å nhß║Ñt kh├┤ng thß╗â l├á 1 tß╗½ /x-y/<8 | HIGH |

| 3419 | Level 4 | FAIL | diagram_perception_error | incorrect_geometric_relation | D├╣ng KO=34 thay v├¼ b├ín k├¡nh ─æ├║ng 50 | MEDIUM |

| 3422 | Level 2 | FAIL | incorrect_geometric_relation | arithmetic_error | D├╣ng sai tß╗╖ lß╗ç tam gi├íc ─æß╗ông dß║íng 3-4-5 | MEDIUM |

| 3434 | Level 4 | FAIL | evaluator_issue | wrong_answer_format | Kh├┤ng c├│ lß╗ùi model; evaluator so 50% (=0.5) vß╗¢i 50 | HIGH |



## 7. Kết luận
- Lỗi chủ đạo là **hình học** (đặc biệt quan hệ hình học + đọc diagram), không phải chủ yếu evaluator.
- Có 2 lỗi hệ thống evaluator cần task riêng (chuẩn hoá `%`); không sửa trong TASK 07.2.
- Các hướng có thể cứu bằng solver/symbolic có bằng chứng: trung tuyến/trọng tâm/inradius/nón cụt/cylinder ratio/coordinate/parallelogram/counting có điều kiện.
- Các lỗi diagram-dependent cần dữ liệu hình/chiến lược multimodal hoặc prompt/tool hỗ trợ dựng hình; không nên fine-tune mù.
