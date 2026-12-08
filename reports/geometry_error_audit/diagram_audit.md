# Diagram Audit — 29 câu có hình (`has_diagram=True`)

Nguồn: `data/evaluation/runs/v5_clean_norag_20261207/predictions.csv` và `data/evaluation/rag_eval_geometry.csv`.

Tổng số: **29 câu có hình** · Đúng: **5** (17,2%) · Sai: **24** (82,8%).
So sánh: câu không hình (71 câu) đúng 29 → **40,8%**.

Kết luận chung: model v5 **không đọc được hình** một cách hiệu quả. Gần hết lỗi ở câu có hình do model suy luận từ văn bản thay vì percep hình. Tuy nhiên, không phải全部 24 câu sai đều do thiếu khả năng đọc hình — một số do sai công thức/tính toán thực sự.

---

## Bảng tóm tắt 29 câu

| ID | Level | KQ | Ref | Pred | Nhóm phụ | Nguyên nhân |
|---|---|---|---|---|---|---|
| 2965 | 5 | SAI | 5/2 | 2√2 | MULTI_STEP + DIAGRAM | Tiếp tuyến nửa hình tròn, cần đọc hình để xác định điểm tiếp xúc |
| 3000 | 2 | ĐÚNG | −2 | −2 | — | Phản chiếu + dịch chuyển, đúng hoàn toàn |
| 3021 | 4 | SAI | 5/16 | 100 | CALCULATION + QUESTION | Hai hình vuông diện tích bằng, cần hình để xác định J |
| 3037 | 1 | SAI | 180° | `Không thể xác định góc quay` | MODEL_REFUSAL | Model từ chối trả lời (không có output số) |
| 3046 | 4 | ĐÚNG | 224 | 224 | — | Thể tích nón bị cắt, đúng hoàn toàn |
| 3058 | 1 | SAI | 10 | `nan` | RUNTIME_ERROR | Output hỏng (runtime error) |
| 3078 | 2 | SAI | 24 | 32 | CALCULATION + DIAGRAM | Hình vuông gấp, cần hình để tính diện tích sau gấp |
| 3114 | 3 | SAI | 4/3 | 4√3/3 | UNPARSEABLE | Évaluation lỗi parsing (`\frac` lồng căn) |
| 3131 | 4 | ĐÚNG | 162 | 162 | — | Hình thang, đúng hoàn toàn |
| 3162 | 4 | SAI | 9 | 23/2 | CALCULATION + DIAGRAM | Diện tích tứ giác qua tọa độ, shoelace sai |
| 3169 | 2 | SAI | 68 | 64 | CALCULATION + DIAGRAM | Diện tích hình vuông nhỏ, sai phép tính |
| 3172 | 1 | SAI | 55 | 10 | DIAGRAM_PERCEPTION | Cần đọc góc từ sơ đồ PRT, QRS |
| 3194 | 3 | SAI | 44 | 10√2 | DIAGRAM_PERCEPTION | Thập giác góc vuông, cần hình để tính chu vi |
| 3199 | 4 | SAI | 80 | 30 | MULTI_STEP + DIAGRAM | Dây đai quanh 3 vòng tròn, a+b |
| 3210 | 4 | SAI | 900π | 1264π | MULTI_STEP + DIAGRAM | Vùng bóng 3 nửa hình tròn, OC=32 CB=36 |
| 3211 | 1 | SAI | 25π | 9π | DIAGRAM_PERCEPTION | Đọc sai bán kính từ hình (3 thay vì 5) |
| 3233 | 3 | SAI | 8 | 1+π | FORMULA + DIAGRAM | Tam giác vuông cân bao quanh nửa hình tròn |
| 3243 | 1 | SAI | 15 | 60° | CALCULATION + DIAGRAM | Góc AXC trong tam giác đều, sai tính toán |
| 3268 | 3 | SAI | 4/25 | y/x² | UNPARSEABLE | Chứa biến, không thể chấm số |
| 3277 | 3 | ĐÚNG | 30° | 30° | — | Góc nhỏ nhất tam giác PQS, đúng hoàn toàn |
| 3278 | 1 | SAI | 3 | 10 | DIAGRAM_PERCEPTION | Tam giác cân, cần hình để xác định x |
| 3313 | 3 | SAI | 7 | 5+12√2 | MULTI_STEP + DIAGRAM | Tiếp tuyến nội chung, cắt trục x |
| 3323 | 2 | SAI | 2π | 7π−18√3 | FORMULA + DIAGRAM | Vùng bóng 7 vòng tròn, công thức sai hoàn toàn |
| 3345 | 1 | SAI | 90 | 91° | CALCULATION + DIAGRAM | Sai 1 độ trong x+y |
| 3367 | 1 | SAI | 72 | 45° | CALCULATION + DIAGRAM | Vùng bóng 20% đường tròn, sai chuyển đổi phần trăm |
| 3397 | 4 | ĐÚNG | √34 | √34 | — | PD, mặt phẳng vuông góc, đúng hoàn toàn |
| 3407 | 4 | SAI | 8 | 6√3 | MULTI_STEP + DIAGRAM | Hình thoi tương tự, diện tích |
| 3419 | 4 | SAI | 1250π | 512π | CALCULATION + DIAGRAM | Nửa hình tròn tâm K |
| 3422 | 2 | SAI | 8 | 6 | CALCULATION + DIAGRAM | Độ dài OP trong hình thang |

---

## Phân loại theo nhóm phụ (tương thích Phase 2)

| Nhóm phụ | Số câu | ID |
|---|---|---|
| **DIAGRAM_PERCEPTION_ERROR** (chính) | 4 | 3172, 3194, 3211, 3278 |
| **DIAGRAM_PERCEPTION_ERROR** (phụ) | 11 | 2965, 3021, 3078, 3162, 3169, 3199, 3210, 3233, 3243, 3313, 3323, 3345, 3367, 3407, 3419, 3422 |
| MULTI_STEP_REASONING_ERROR (chính) | 5 | 2965, 3199, 3210, 3313, 3407 |
| CALCULATION_ERROR (chính) | 6 | 3021, 3078, 3162, 3169, 3243, 3345, 3367, 3419, 3422 |
| FORMULA_ERROR (chính) | 2 | 3233, 3323 |
| MODEL_REFUSAL | 1 | 3037 |
| RUNTIME_ERROR | 1 | 3058 |
| UNPARSEABLE | 2 | 3114, 3268 |

> Tổng > 29 vì một câu có thể nằm nhiều nhóm phụ.

---

## Phân loại diagram_dependency

| Lớp | Định nghĩa | Số câu | ID |
|---|---|---|---|
| **DIAGRAM_REQUIRED** | Cần hình để xác định điểm, góc, đoạn thẳng, quan hệ | 12 | 2965, 3021, 3078, 3172, 3194, 3210, 3199, 3233, 3243, 3313, 3407, 3419 |
| **DIAGRAM_AND_REASONING_REQUIRED** | Cần đọc hình + suy luận nhiều bước | 10 | 3078, 3162, 3169, 3199, 3210, 3233, 3313, 3323, 3345, 3367, 3407, 3419, 3422 |
| **TEXT_SUFFICIENT** | Hình minh họa, dữ kiện đủ trong văn bản | 7 | 3000, 3046, 3131, 3277, 3397, 3278, 3345 |

> Một câu có thể nằm nhiều lớp do nhiều yếu tố.

---

## Chi tiết từng câu (dựa trên Asy code và question)

### 2965 (Level 5, SAI)
**Q:** Hình vuông ABCD cạnh 2. Nửa hình tròn đường kính AB bên trong, tiếp tuyến từ C cắt AD tại E. Tìm CE.
**Ref:** 5/2 | **Pred:** 2√2
**Hình:** Asy code có sẵn (`has_diagram=True`).
**Nhóm:** DIAGRAM_REQUIRED + MULTI_STEP_REASONING_ERROR.
**Nguyên nhân:** Cần vẽ nửa hình tròn, xác định điểm tiếp xúc từ C, rồi tính CE. Model trả 2√2 thay vì 2.5 → sai công thức tiếp tuyến/hình vuông.
**Hướng xử lý:** Cải thiện Geometry Solver cho bài toán tiếp tuyến + hình vuông.

### 3000 (Level 2, ĐÚNG)
**Q:** Điểm A(3,3) phản chiếu qua trục x, rồi dịch 2 đơn vị trái. Tọa độ A''.
**Ref:** −2 | **Pred:** −2
**Kết luận:** Đúng hoàn toàn. Không cần đọc hình (toán tọa độ thuần túy).

### 3021 (Level 4, SAI)
**Q:** Hai hình vuông diện tích bằng, B,E,C,H trên đường thẳng, AC kéo dài đến J (trung điểm GH). Tỷ lệ phần trăm tô bóng.
**Ref:** 5/16 | **Pred:** 100
**Nhóm:** CALCULATION_ERROR + QUESTION_UNDERSTANDING_ERROR + DIAGRAM_REQUIRED.
**Nguyên nhân:** Model trả 100 (không liên quan), cần hình để xác định điểm J và tỷ lệ diện tích.
**Hướng xử lý:** Geometry Solver cần xử lý hình vuông đồng diện tích và tỷ lệ phần trăm.

### 3037 (Level 1, SAI)
**Q:** Góc quay tính bằng độ xung quanh điểm C ánh xạ hình tối sang hình ảnh sáng.
**Ref:** 180° | **Pred:** `Không thể xác định góc quay`
**Nhóm:** MODEL_REFUSAL.
**Nguyên nhân:** Model từ chối trả lời, không có output số.
**Hướng xử lý:** Cải thiện prompt, hạn chế từ chối.

### 3046 (Level 4, ĐÚNG)
**Q:** Nón bị cắt R=8, r=4, h=6. Thể tích = nπ, tìm n.
**Ref:** 224 | **Pred:** 224
**Kết luận:** Đúng hoàn toàn. Công thức thể tích nón bị cắt được áp dụng đúng.

### 3058 (Level 1, SAI)
**Q:** Diện tích tam giác = 40, tìm r.
**Ref:** 10 | **Pred:** `nan`
**Nhóm:** RUNTIME_ERROR.
**Nguyên nhân:** Output hỏng (runtime), không có dự đoán hợp lệ.
**Hướng xử lý:** Kiểm tra pipeline sinh output.

### 3078 (Level 2, SAI)
**Q:** Hình vuông 8×8 gấp theo đường chéo, rồi gấp đỉnh góc phải đến trung điểm hypotenuese. Diện tích HCN kết quả.
**Ref:** 24 | **Pred:** 32
**Nhóm:** CALCULATION_ERROR + DIAGRAM_REQUIRED + DIAGRAM_AND_REASONING_REQUIRED.
**Nguyên nhân:** Cần mô phỏng giấy giập từ hình, model sai diện tích.
**Hướng xử lý:** Geometry Solver cần mô phỏng giấy giập (folding geometry).

### 3114 (Level 3, SAI - UNPARSEABLE)
**Q:** Thể tích kim tự tháp đáy là mặt của khối lập phương cạnh 2, đỉnh là tâm khối.
**Ref:** 4/3 | **Pred:** `4√3/3`
**Nhóm:** UNPARSEABLE (evaluator lỗi parsing phân số lồng căn).
**Nguyên nhân:** Thực chất 4√3/3 ≠ 4/3, nhưng evaluator không parse được `\frac{4\sqrt{3}}{3}` đúng cách.
**Hướng xử lý:** Sửa evaluator cho LaTeX phân số lồng căn.

### 3131 (Level 4, ĐÚNG)
**Q:** Hình thang WXYZ, WX||ZY, WY⊥ZY, YZ=12, tan Z=1.5, tan X=3. Diện tích.
**Ref:** 162 | **Pred:** 162
**Kết luận:** Đúng hoàn toàn. Hình thang không thực sự cần hình (dữ kiện đầy đủ trong văn bản).

### 3162 (Level 4, SAI)
**Q:** Tọa độ A(0,1), B(1,3), C(5,2), D(4,0). Diện tích tứ giác ABCD.
**Ref:** 9 | **Pred:** 23/2
**Nhóm:** CALCULATION_ERROR + DIAGRAM_REQUIRED.
**Nguyên nhân:** Công thức shoelace, model tính sai (11.5 thay vì 9).
**Hướng xử lý:** Geometry Solver cần công thức shoelace chính xác.

### 3169 (Level 2, SAI)
**Q:** Diện tích ABCD = 100 cm² (hình vuông, cạnh 10), AE=2. Diện tích EFGH.
**Ref:** 68 | **Pred:** 64
**Nhóm:** CALCULATION_ERROR + DIAGRAM_REQUIRED.
**Nguyên nhân:** Cần hình để xác định vị trí E,F,G,H, model sai phép tính gần đúng.
**Hướng xử lý:** Geometry Solver cần xử lý hình vuông bên trong hình vuông.

### 3172 (Level 1, SAI)
**Q:** PRT và QRS là đường thẳng. Tìm x.
**Ref:** 55 | **Pred:** 10
**Nhóm:** DIAGRAM_PERCEPTION_ERROR (chính).
**Nguyên nhân:** Cần đọc góc từ sơ đồ để thiết lập phương trình. Model không đọc được hình.
**Hướng xử lý:** Cần vision module hoặc Asy parser để trích xuất góc từ hình.

### 3194 (Level 3, SAI)
**Q:** Thập giác các cạnh kề góc vuông. Perimeter?
**Ref:** 44 | **Pred:** 10√2
**Nhóm:** DIAGRAM_PERCEPTION_ERROR (chính).
**Nguyên nhân:** Cần hình để biết độ dài từng cạnh thập giác.
**Hướng xử lý:** Asy parser để trích xuất độ dài đoạn thẳng từ code hình.

### 3199 (Level 4, SAI)
**Q:** Dây đai quanh 3 vòng tròn bán kính 10. Dạng a+bπ, tìm a+b.
**Ref:** 80 | **Pred:** 30
**Nhóm:** MULTI_STEP_REASONING_ERROR + DIAGRAM_REQUIRED.
**Nguyên nhân:** Phần thẳng (3×20=60) + phần cong (3×120° arc = 20π). a=60, b=20, a+b=80. Model trả 30.
**Hướng xử lý:** Geometry Solver cần bài toán dây đai quanh các đường tròn.

### 3210 (Level 4, SAI)
**Q:** K,O,M tâm 3 nửa hình tròn. OC=32, CB=36. Diện tích vùng bóng.
**Ref:** 900π | **Pred:** 1264π
**Nhóm:** MULTI_STEP_REASONING_ERROR + DIAGRAM_REQUIRED.
**Nguyên nhân:** Cần hình để xác định bán kính từng nửa hình tròn và vùng bóng.
**Hướng xử lý:** Geometry Solver cần xử lý vùng học hình tròn (shaded region).

### 3211 (Level 1, SAI)
**Q:** Hình tròn tâm C, diện tích dưới dạng hàm của π.
**Ref:** 25π | **Pred:** 9π
**Nhóm:** DIAGRAM_PERCEPTION_ERROR (chính).
**Nguyên nhân:** Đọc sai bán kính từ hình (3 thay vì 5). 3²π=9π thay vì 5²π=25π.
**Hướng xử lý:** Cần đọc chính xác bán kính từ sơ đồ.

### 3233 (Level 3, SAI)
**Q:** Tam giác vuông cân ABC bao quanh nửa hình tròn diện tích 2π, tâm O trên AB, tiếp xúc AC, BC.
**Ref:** 8 | **Pred:** 1+π
**Nhóm:** FORMULA_ERROR + DIAGRAM_REQUIRED.
**Nguyên nhân:** Nửa hình tròn diện tích 2π → r=2. Tam giác vuông cân với bán kính nội tiếp (dạng nửa) r=2. Diện tích = 8. Model trả 1+π.
**Hướng xử lý:** Geometry Solver cần bài toán tam giác bao quanh nửa hình tròn.

### 3243 (Level 1, SAI)
**Q:** Tam giác đều ABC, BC kéo dài đến X sao cho AC=CX. Góc AXC?
**Ref:** 15 | **Pred:** 60°
**Nhóm:** CALCULATION_ERROR + DIAGRAM_REQUIRED.
**Nguyên nhân:** Tính sai góc (hoặc hiểu nhầm góc cần tìm).
**Hướng xử lý:** Geometry Solver cần bài toán góc ngoài tam giác đều.

### 3268 (Level 3, SAI - UNPARSEABLE)
**Q:** Hai tam giác đế song song. Tỷ lệ diện tích nhỏ/lớn dưới dạng phân số.
**Ref:** 4/25 | **Pred:** `y/x²`
**Nhóm:** UNPARSEABLE (chứa biến).
**Nguyên nhân:** Prediction chứa biểu thức biến, không phải số.
**Hướng xử lý:** Evaluator cần xử lý biểu thức chứa biến hoặc đánh là UNPARSEABLE để soát tay.

### 3277 (Level 3, ĐÚNG)
**Q:** 4 vòng tròn bán kính 1, tâm P,Q,R,S, tiếp xúc và với cạnh tam giác ABC. Góc nhỏ nhất PQS?
**Ref:** 30° | **Pred:** 30°
**Kết luận:** Đúng hoàn toàn.

### 3278 (Level 1, SAI)
**Q:** Tam giác, ∠A=∠B. Tìm x.
**Ref:** 3 | **Pred:** 10
**Nhóm:** DIAGRAM_PERCEPTION_ERROR (chính).
**Nguyên nhân:** Cần hình để biết x là góc nào hay cạnh nào.
**Hướng xử lý:** Cần vision/Asy parser.

### 3313 (Level 3, SAI)
**Q:** Vòng tròn đơn vị tâm (5,0), vòng tròn bán kính 2 tâm (11,0). Tiếp tuyến nội chung cắt trục x tại Q(a,0). Tìm a.
**Ref:** 7 | **Pred:** 5+12√2
**Nhóm:** MULTI_STEP_REASONING_ERROR + DIAGRAM_REQUIRED.
**Nguyên nhân:** Cần vẽ hai vòng tròn và tiếp tuyến, dùng tam giác đồng dạng.
**Hướng xử lý:** Geometry Solver cần bài toán tiếp tuyến chung hai đường tròn.

### 3323 (Level 2, SAI)
**Q:** 7 vòng tròn bán kính 1 (1 giữa, 6 quanh). Diện tích vùng bóng.
**Ref:** 2π | **Pred:** 7π−18√3
**Nhóm:** FORMULA_ERROR + DIAGRAM_REQUIRED.
**Nguyên nhân:** Hình chữ nhật chứa các vòng tròn (4×2=8) trừ 7π = 8−2π. Model trả công thức hoàn toàn sai.
**Hướng xử lý:** Geometry Solver cần bài toán diện tích giữa các đường tròn xếp heo.

### 3345 (Level 1, SAI)
**Q:** Trong ABC, x+y là bao nhiêu?
**Ref:** 90 | **Pred:** 91°
**Nhóm:** CALCULATION_ERROR + DIAGRAM_REQUIRED.
**Nguyên nhân:** Sai 1 độ, có thể do đọc góc từ hình sai.
**Hướng xử lý:** Geometry Solver cần tính tổng góc tam giác.

### 3367 (Level 1, SAI)
**Q:** Tâm đường tròn O. Vùng bóng = 20% diện tích đường tròn. Tìm x.
**Ref:** 72 | **Pred:** 45°
**Nhóm:** CALCULATION_ERROR + DIAGRAM_REQUIRED.
**Nguyên nhân:** 20% × 360° = 72°. Model trả 45° (sai).
**Hướng xử lý:** Geometry Solver cần chuyển đổi phần trăm sang độ quay.

### 3397 (Level 4, ĐÚNG)
**Q:** Tam giác PAB và hình vuông ABCD trong các mặt phẳng vuông góc. PA=3, PB=4, AB=5. Tìm PD.
**Ref:** √34 | **Pred:** √34
**Kết luận:** Đúng hoàn toàn. Hình 3D nhưng có thể giải bằng Pythagoras (không thực sự cần đọc hình).

### 3407 (Level 4, SAI)
**Q:** Hình thoi ABCD ~ BFDE. Diện tích ABCD=24, ∠BAD=60°. Diện tích BFDE.
**Ref:** 8 | **Pred:** 6√3
**Nhóm:** MULTI_STEP_REASONING_ERROR + DIAGRAM_REQUIRED.
**Nguyên nhân:** Cần hình để xác định tỉ số đồng dạng của hai hình thoi.
**Hướng xử lý:** Geometry Solver cần bài toán hình thoi đồng dạng.

### 3419 (Level 4, SAI)
**Q:** K,O,M tâm 3 nửa hình tròn. OC=32, CB=36. Diện tích nửa hình tròn tâm K.
**Ref:** 1250π | **Pred:** 512π
**Nhóm:** CALCULATION_ERROR + DIAGRAM_REQUIRED.
**Nguyên nhân:** Cần hình để xác định bán kính đường tròn tâm K.
**Hướng xử lý:** Geometry Solver cần xử lý nửa hình tròn liên kết.

### 3422 (Level 2, SAI)
**Q:** 3 tam giác cân đồng dạng DAO, AOB, OBC. AD=AO=OB=BC=10, AB=DO=OC=12. Hình thang ABCD. OP⊥AB. Tìm OP.
**Ref:** 8 | **Pred:** 6
**Nhóm:** CALCULATION_ERROR + DIAGRAM_REQUIRED.
**Nguyên nhân:** Cần hình để xây dựng hình thang và tính chiều cao OP.
**Hướng xử lý:** Geometry Solver cần bài toán tam giác cân đồng dạng trong hình thang.

---

## Kết luận diagram audit

1. **5/29 câu đúng** (17,2%) — tất cả là câu có thể giải mà không cần thực sự đọc hình (toán tọa độ, công thức chius).
2. **24/29 câu sai** (82,8%) — trong đó:
   - 4 câu chính là DIAGRAM_PERCEPTION_ERROR (cần đọc hình)
   - 16 câu có DIAGRAM_PERCEPTION_ERROR làm nhóm phụ
   - 4 câu UNPARSEABLE/RUNTIME_ERROR/MODEL_REFUSAL (không liên quan đến hình)
3. Model v5 **không có module đọc hình** — `geometry_verify.supports()` nhận diện 75/100 câu là hình học nhưng chỉ tính được 3/100 giá trị kỳ vọng; `solver_first.try_solve()` giải được 0/100 câu hình học.
4. **Không thể kết luận tất cả 24 câu sai đều do thiếu đọc hình** — một phần là sai công thức/tính toán thực sự ngay cả khi có dữ kiện văn bản.
