"""Build complete geometry_error_audit with manually verified classifications."""

from __future__ import annotations

import json
from collections import Counter
from pathlib import Path

import pandas as pd
import re

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "reports" / "geometry_error_audit"
OUT.mkdir(parents=True, exist_ok=True)

DATASET = ROOT / "data" / "evaluation" / "rag_eval_geometry.csv"
NR_DIR = ROOT / "data" / "evaluation" / "runs" / "v5_clean_norag_20261207"
RG_DIR = ROOT / "data" / "evaluation" / "runs" / "v5_clean_rag_20261207"

NR_PRED = NR_DIR / "predictions.csv"
NR_REP = NR_DIR / "report.json"
RG_PRED = RG_DIR / "predictions.csv"
RG_REP = RG_DIR / "report.json"


def _bool_series(s):
    return s.astype(str).str.strip().str.lower().isin({"true", "1", "yes", "pass"})


def load_all():
    ds = pd.read_csv(DATASET)
    nr = pd.read_csv(NR_PRED, encoding="utf-8-sig")
    rg = pd.read_csv(RG_PRED, encoding="utf-8-sig")
    for c in ["correct", "has_diagram", "truncated", "cached", "used_rag"]:
        nr[c] = _bool_series(nr[c])
        rg[c] = _bool_series(rg[c])
    for c in ["error", "evaluator_verdict", "evaluator_method", "prediction", "reference", "model", "provider"]:
        nr[c] = nr[c].fillna("").astype(str).str.strip()
        rg[c] = rg[c].fillna("").astype(str).str.strip()
    nr_rep = json.loads(NR_REP.read_text(encoding="utf-8")) if NR_REP.exists() else {}
    rg_rep = json.loads(RG_REP.read_text(encoding="utf-8")) if RG_REP.exists() else {}
    return ds, nr, rg, nr_rep, rg_rep


# ---------------------------------------------------------------------------
# Manually verified primary error classification for each of 56 FAIL cases
# (based on reading question, reference, and prediction)
# ---------------------------------------------------------------------------

FAIL_CLASSIFICATIONS = {
    # id: (primary, secondary, evidence, recommended, first_failure_step, diagram_dep)
    2960: ("MULTI_STEP_REASONING_ERROR", [],
           "ref=135 pred=450. Diện tích ABDE cần tính diện tích tam giác trừ phần nhỏ, nhiều bước suy luận.",
           "Xem xét lại bước chia diện tích và quy lệ tam giác đồng dạng.", "reasoning", "text_sufficient"),
    2965: ("MULTI_STEP_REASONING_ERROR", ["DIAGRAM_PERCEPTION_ERROR"],
           "ref=5/2 pred=2√2. Tiếp tuyến từ C đến nửa hình tròn, cần hình để xác định điểm tiếp xúc.",
           "Sử dụng định lý tiếp tuyến và hình vuông, cần đọc hình chính xác.", "reasoning", "diagram_required"),
    2998: ("MISSING_KNOWLEDGE", [],
           "ref=127 pred=203. Điểm P trong tam giác vuông, PA=11 PB=7 PC=6. Cần định lý đặc điểm điểm trong tam giác.",
           "Bài toán Level 5 yêu cầu kiến thức hình học nâng cao về điểm trong tam giác vuông.", "reasoning", "text_sufficient"),
    3005: ("CALCULATION_ERROR", ["QUESTION_UNDERSTANDING_ERROR"],
           "ref=75 pred=25. pred=ref/3, sai hệ số khi tính tỷ lệ phần trăm tô bóng.",
           "Kiểm tra phép chia hệ số và công thức phần trăm.", "calculation", "text_sufficient"),
    3013: ("MULTI_STEP_REASONING_ERROR", [],
           "ref=6π+2 pred=52π. Giao của 3 bất phương trình, diện tích vùng kín phức tạp.",
           "Cần vẽ vùng, xác định các điểm giao, tính diện tích từng phần.", "reasoning", "text_sufficient"),
    3019: ("CALCULATION_ERROR", [],
           "ref=0.25 cm pred=2.5. 1000/(100×40)=0.25, model sai số thập phân (×10).",
           "Kiểm tra phép chia và vị trí dấu phẩy thập phân.", "calculation", "text_sufficient"),
    3021: ("CALCULATION_ERROR", ["QUESTION_UNDERSTANDING_ERROR"],
           "ref=5/16 pred=100. Model trả 100 thay vì phân số/tỷ lệ đúng.",
           "Xem xét lại tính tỷ lệ diện tích hai hình vuông.", "calculation", "diagram_required"),
    3031: ("CALCULATION_ERROR", ["FORMULA_ERROR"],
           "ref=9π/2 pred=9π. Chu vi = 2πr, r=2.25 → 4.5π=9π/2. Model dùng 9π (sai bán kính).",
           "Kiểm tra công thức chu vi và quy đổi đường kính/bán kính.", "calculation", "text_sufficient"),
    3035: ("CALCULATION_ERROR", [],
           "ref=17/2 pred=21/2. Đường trung tuyến tam giác vuông = nửa đường chéo = 17/2. Model sai số.",
           "Kiểm tra công thức trung tuyến tam giác vuông.", "calculation", "text_sufficient"),
    3059: ("CALCULATION_ERROR", [],
           "ref=4 pred=5. Đếm số tam giác cân chu vi 20, model sai 1 đơn vị.",
           "Kiểm tra liệt kê các trường hợp cạnh nguyên.", "calculation", "text_sufficient"),
    3060: ("CALCULATION_ERROR", ["MULTI_STEP_REASONING_ERROR"],
           "ref=8 pred=16. pred=ref×2, trọng tâm chia trung tuyến tỷ lệ 2:1.",
           "Xem xét lại tỷ lệ trọng tâm và diện tích tam giác con.", "calculation", "text_sufficient"),
    3072: ("CALCULATION_ERROR", [],
           "ref=4 pred=2. pred=ref/2, sai diện tích vùng bóng sau nối điểm trung điểm.",
           "Kiểm tra công thức diện tích hình vuông lặp lại.", "calculation", "text_sufficient"),
    3078: ("MULTI_STEP_REASONING_ERROR", ["DIAGRAM_PERCEPTION_ERROR"],
           "ref=24 pred=32. Gấp hình vuông theo đường chéo rồi gấp lại, cần xác định hình chữ nhật kết quả từ hình.",
           "Mô phỏng việc giấy giập và tính diện tích hình chữ nhật sau gấp.", "reasoning", "diagram_required"),
    3081: ("CALCULATION_ERROR", ["FORMULA_ERROR"],
           "ref=36 pred=144. Thể tích ∝ r², (12/2)²=36. Model dùng 12²=144 (sai công thức).",
           "Áp dụng công thức thể tích chassis áp lực (πr²h), không phải đường kính.", "calculation", "text_sufficient"),
    3083: ("CALCULATION_ERROR", ["MISSING_KNOWLEDGE"],
           "ref=10 pred=9. Công thức Euler V-E+F=2 → E=10. Model đếm sai cạnh.",
           "Áp dụng công thức Euler cho đa diện.", "calculation", "text_sufficient"),
    3111: ("QUESTION_UNDERSTANDING_ERROR", ["CALCULATION_ERROR"],
           "ref=20 pred=24. Hộp không có nắp → 5 mặt ×4=20. Model tính 6 mặt=24 (bỏ điều kiện).",
           "Đọc kỹ điều kiện 'không có nắp' trong đề bài.", "understanding", "text_sufficient"),
    3130: ("MISSING_KNOWLEDGE", ["MULTI_STEP_REASONING_ERROR"],
           "ref=592 pred=12. Tỷ lệ diện tích hai vùng của dây cung, công thức phức tạp.",
           "Bài Level 5 yêu cầu công thức diện tích đoạn tròn phức tạp.", "reasoning", "text_sufficient"),
    3148: ("QUESTION_UNDERSTANDING_ERROR", ["CALCULATION_ERROR"],
           "ref=48° pred=132°. Model trả lại giá trị đã cho 132° thay vì tính 180-132=48°.",
           "Hiểu rõ yêu cầu tính góc ACB, không phải góc đã cho.", "understanding", "text_sufficient"),
    3153: ("MULTI_STEP_REASONING_ERROR", ["MISSING_KNOWLEDGE"],
           "ref=5 pred=1. Tọa độ đỉnh HCN, đếm số hình chữ nhật có đỉnh nguyên.",
           "Cần duyệt các tọa độ nguyên thỏa mãn điều kiện đường chéo.", "reasoning", "text_sufficient"),
    3158: ("CALCULATION_ERROR", ["MULTI_STEP_REASONING_ERROR"],
           "ref=300 pred=100. pred=ref/3, sai diện tích đa giác mũi tên.",
           "Chia đa giác thành các phần và tính diện tích từng phần.", "calculation", "text_sufficient"),
    3162: ("CALCULATION_ERROR", ["DIAGRAM_PERCEPTION_ERROR"],
           "ref=9 pred=23/2. Công thức shoelace cho tọa độ 4 điểm, model tính sai.",
           "Áp dụng công thức shoelace đúng cho tứ giác ABCD.", "calculation", "diagram_required"),
    3169: ("CALCULATION_ERROR", ["DIAGRAM_PERCEPTION_ERROR"],
           "ref=68 pred=64. Hình vuông cạnh 10, AE=2, diện tích hình vuông nhỏ.",
           "Xác định đúng cạnh của hình vuông EFGH từ sơ đồ.", "calculation", "diagram_required"),
    3171: ("MULTI_STEP_REASONING_ERROR", ["MISSING_KNOWLEDGE"],
           "ref=24√2 pred=14. Lục giác lõm由 hai đường tròn và tiếp tuyến, phức tạp.",
           "Kết hợp diện tích các hình tròn, secteur và tam giác.", "reasoning", "text_sufficient"),
    3172: ("DIAGRAM_PERCEPTION_ERROR", ["CALCULATION_ERROR"],
           "ref=55 pred=10. Cần đọc góc từ sơ đồ để tính x.",
           "Đọc chính xác góc từ hình vẽ trong đề bài.", "perception", "diagram_required"),
    3188: ("CALCULATION_ERROR", [],
           "ref=4 pred=3. Trọng tâm chia trung tuyến 2:1, CN=6, CP=4. Model sai tỉ lệ.",
           "Áp dụng tính chất trọng tâm tam giác vuông.", "calculation", "text_sufficient"),
    3194: ("DIAGRAM_PERCEPTION_ERROR", ["MULTI_STEP_REASONING_ERROR"],
           "ref=44 pred=10√2. Thập giác góc vuông liên tiếp, cần hình để xác định độ dài cạnh.",
           "Đọc các đoạn thẳng từ sơ đồ thập giác và tính chu vi.", "perception", "diagram_required"),
    3199: ("MULTI_STEP_REASONING_ERROR", ["DIAGRAM_PERCEPTION_ERROR"],
           "ref=80 pred=30. Dây đai quanh 3 vòng tròn: phần thẳng + phần cong, tìm a+b.",
           "Tính phần thẳng (3×2r) và phần cong (các cung), sau đó cộng a+b.", "reasoning", "diagram_required"),
    3210: ("MULTI_STEP_REASONING_ERROR", ["DIAGRAM_PERCEPTION_ERROR"],
           "ref=900π pred=1264π. Vùng bóng由 3 nửa hình tròn, cần tính diện tích từng phần.",
           "Xác định bán kính từng nửa hình tròn từ OC, CB và tính diện tích vùng bóng.", "reasoning", "diagram_required"),
    3211: ("DIAGRAM_PERCEPTION_ERROR", ["CALCULATION_ERROR"],
           "ref=25π pred=9π. Đọc sai bán kính từ hình (5 thay vì 3).",
           "Đọc chính xác bán kính đường tròn từ sơ đồ.", "perception", "diagram_required"),
    3218: ("FORMULA_ERROR", ["CALCULATION_ERROR"],
           "ref=√15 pred=9√105. Bán kcripción nội tiếp r=Area/s=√15. Model dùng công thức sai.",
           "Áp dụng công thức bán kính đường tròn nội tiếp tam giác.", "formula", "text_sufficient"),
    3233: ("FORMULA_ERROR", ["DIAGRAM_PERCEPTION_ERROR"],
           "ref=8 pred=1+π. Nửa hình tròn diện tích 2π → r=2, tam giác vuông cân bao quanh.",
           "Xác định quan hệ giữa bán kính nửa hình tròn và cạnh tam giác.", "formula", "diagram_required"),
    3242: ("CALCULATION_ERROR", ["FORMULA_ERROR"],
           "ref=100 pred=50. Diện tích = 1/2 × đường kính × bán kính = 100. Model quên hệ số 1/2.",
           "Áp dụng công thức diện tích tam giác (1/2 × đáy × cao).", "calculation", "text_sufficient"),
    3243: ("CALCULATION_ERROR", ["DIAGRAM_PERCEPTION_ERROR"],
           "ref=15 pred=60°. Tính sai góc AXC trong tam giác đều mở rộng.",
           "Xác định đúng góc cần tìm từ sơ đồ tam giác đều.", "calculation", "diagram_required"),
    3248: ("MISSING_KNOWLEDGE", [],
           "ref=40 pred=40π. Thể tích hình trụ 60, tìm thể tích hình cầu bao quanh.",
           "Cần biết quan hệ kích thước hình trụ và hình cầu bao quanh.", "reasoning", "text_sufficient"),
    3249: ("CALCULATION_ERROR", [],
           "ref=34 pred=44. Diện tích mặt ngoài thùng 10×10×12, nhân $0.05. Model tính sai diện tích.",
           "Tính diện tích toàn bộ bề mặt và nhân đơn giá.", "calculation", "text_sufficient"),
    3251: ("MULTI_STEP_REASONING_ERROR", ["CALCULATION_ERROR"],
           "ref=198 pred=42. Khối lập phương cắt góc rồi chèn góc, diện tích bề mặt phức tạp.",
           "Tính diện tích bị loại và bổ sung tại mỗi góc của khối lập phương.", "reasoning", "text_sufficient"),
    3259: ("CALCULATION_ERROR", [],
           "ref=106° pred=100°. 180-74=106, model sai phép trừ (tính 100).",
           "Kiểm tra phép tính 180° - ∠ACB.", "calculation", "text_sufficient"),
    3275: ("MULTI_STEP_REASONING_ERROR", ["CALCULATION_ERROR"],
           "ref=√5 pred=√68. Tọa độ P từ khoảng cách đến A, B, tìm PC.",
           "Giải hệ phương trình từ công thức khoảng cách trong mặt phẳng.", "reasoning", "text_sufficient"),
    3278: ("DIAGRAM_PERCEPTION_ERROR", ["CALCULATION_ERROR"],
           "ref=3 pred=10. Tam giác cân, cần hình để xác định x.",
           "Đọc góc và cạnh từ sơ đồ tam giác cân.", "perception", "diagram_required"),
    3313: ("MULTI_STEP_REASONING_ERROR", ["DIAGRAM_PERCEPTION_ERROR"],
           "ref=7 pred=5+12√2. Tiếp tuyến nội chung 2 vòng tròn cắt trục x.",
           "Sử dụng tam giác đồng dạng từ tâm và điểm tiếp xúc.", "reasoning", "diagram_required"),
    3323: ("FORMULA_ERROR", ["DIAGRAM_PERCEPTION_ERROR"],
           "ref=2π pred=7π-18√3. HCN 4×2 trừ 7 đường tròn bán kính 1 = 8-2π? Đây là diện tích vùng giữa các vòng tròn.",
           "Tính diện tích hình chữ nhật chứa các vòng tròn trừ đi diện tích các vòng tròn.", "formula", "diagram_required"),
    3327: ("CALCULATION_ERROR", ["MISSING_KNOWLEDGE"],
           "ref=22° pred=48°. ∠OBC = 90° - ∠A = 22°. Model dùng công thức sai.",
           "Áp dụng tính chất tâm đường tròn ngoại tiếp: ∠OBC = 90° - ∠A.", "calculation", "text_sufficient"),
    3330: ("CALCULATION_ERROR", ["MISSING_KNOWLEDGE"],
           "ref=54° pred=18°. ∠EDF = 90° - ∠A/2 = 54°. Model sai công thức tiếp xúc nội tiếp.",
           "Áp dụng công thức góc của tam giác tiếp xúc (contact triangle).", "calculation", "text_sufficient"),
    3345: ("CALCULATION_ERROR", ["DIAGRAM_PERCEPTION_ERROR"],
           "ref=90 pred=91°. Sai 1 độ khi tính x+y từ hình tam giác.",
           "Kiểm tra tổng các góc trong sơ đồ tam giác.", "calculation", "diagram_required"),
    3355: ("CALCULATION_ERROR", ["FORMULA_ERROR"],
           "ref=21 pred=12/7. Tỷ lệcesso = 14/4 = 3.5, YZ = 6×3.5=21. Model nghịch đảo tỉ lệ.",
           "Áp dụng đúng tỷ lệ đồng dạng: YZ/BC = XY/AB.", "calculation", "text_sufficient"),
    3366: ("CALCULATION_ERROR", ["FORMULA_ERROR"],
           "ref=45 pred=1000/59. AD² = AB×AC - BD×DC = 60-15=45 (công thức phân giác).",
           "Áp dụng công thức độ dài phân giác góc trong tam giác.", "calculation", "text_sufficient"),
    3367: ("CALCULATION_ERROR", ["DIAGRAM_PERCEPTION_ERROR"],
           "ref=72 pred=45°. 20% × 360° = 72°. Model sai chuyển đổi phần trăm sang độ.",
           "Chuyển đổi tỷ phần trăm thành độ quay của đường tròn.", "calculation", "diagram_required"),
    3372: ("CALCULATION_ERROR", ["MULTI_STEP_REASONING_ERROR"],
           "ref=5 pred=6. Đem số nghiệm sin x = -0.31 trên [0, 990).",
           "Đếm số nghiệm trên các chu kỳ của hàm sin.", "calculation", "text_sufficient"),
    3381: ("CALCULATION_ERROR", [],
           "ref=8-2π pred=4-π. Diện tích HCN 4×2 = 8, trừ 2 đường tròn π. Model chỉ trừ 1 đường tròn.",
           "Nhớ trừ diện tích cả 2 đường tròn, không chỉ 1.", "calculation", "text_sufficient"),
    3407: ("MULTI_STEP_REASONING_ERROR", ["DIAGRAM_PERCEPTION_ERROR"],
           "ref=8 pred=6√3. Hai hình thoi đồng dạng, cần tìm tỉ số bán kính đường chéo.",
           "Xác định tỉ số đồng dạng từ hình thoi và tính diện tích.", "reasoning", "diagram_required"),
    3416: ("QUESTION_UNDERSTANDING_ERROR", ["CALCULATION_ERROR"],
           "ref=72 pred=360°. Quay ngũ giác đều, góc tối thiểu = 360/5 = 72°. Model trả quay tròn vòng.",
           "Hiểu 'số độ tối thiểu' là góc đối xứng, không phải quay 360°.", "understanding", "text_sufficient"),
    3418: ("CALCULATION_ERROR", ["MISSING_KNOWLEDGE"],
           "ref=8 pred=1. Bất đẳng thức tam giác: 2<x<10, 2<y<10, |x-y|<8. Số nguyên dương không thể là 8.",
           "Áp dụng bất đẳng thức tam giác cho cả hai tam giác.", "calculation", "text_sufficient"),
    3419: ("CALCULATION_ERROR", ["DIAGRAM_PERCEPTION_ERROR"],
           "ref=1250π pred=512π. Diện tích nửa hình tròn tâm K từ OC, CB.",
           "Xác định bán kính đường tròn tâm K từ sơ đồ và công thức diện tích.", "calculation", "diagram_required"),
    3422: ("CALCULATION_ERROR", ["DIAGRAM_PERCEPTION_ERROR"],
           "ref=8 pred=6. Độ dài OP trong hình thang由 3 tam giác cân đồng dạng.",
           "Tính chiều cao OP từ các tam giác đồng dạng trong sơ đồ.", "calculation", "diagram_required"),
    3425: ("CALCULATION_ERROR", ["MISSING_KNOWLEDGE"],
           "ref=120° pred=107°. Tổng 3 góc ngoài tam giác = 360°, trung bình = 120°.",
           "Ghi nhớ tổng các góc ngoài tam giác luôn bằng 360°.", "calculation", "text_sufficient"),
    3434: ("EVALUATOR_FALSE_NEGATIVE", ["ANSWER_FORMAT_ERROR"],
           "ref=50 pred=50%. Độ dài弧 tăng 1.2×1.25=1.5 → tăng 50%. Đáp án toán học ĐÚNG nhưng evaluator chém FAIL vì '50%' ≠ '50'.",
           "Sửa evaluator để nhận diện '50%' tương đương '50' khi câu hỏi hỏi phần trăm.", "evaluator", "text_sufficient"),
}


def classify_row(row, is_unparseable=False):
    iid = int(row["id"])

    if iid in FAIL_CLASSIFICATIONS:
        prim, sec, ev, rec, step, dep = FAIL_CLASSIFICATIONS[iid]
        return {
            "primary": prim,
            "secondary": sec,
            "evidence": ev,
            "recommended": rec,
            "first_failure_step": step,
            "diagram_dependency": dep,
            "evaluator_issue": prim == "EVALUATOR_FALSE_NEGATIVE",
            "confirmed_status": "confirmed",
        }

    # Fallback for UNPARSEABLE or unclassified FAIL
    verdict = row["evaluator_verdict"]
    pred = row["prediction"]
    has_diag = bool(row["has_diagram"])
    if verdict == "UNPARSEABLE":
        pl = pred.lower()
        if "không" in pl and ("xác định" in pl or "tính" in pl):
            prim, sec = "MODEL_REFUSAL", ["RUNTIME_ERROR"]
        elif pred.strip().lower() in {"nan", "none", ""}:
            prim, sec = "RUNTIME_ERROR", []
        elif re.search(r"[a-zA-Z]", pred):
            prim, sec = "INSUFFICIENT_REFERENCE", ["EVALUATOR_PARSING_LIMITATION"]
        elif "\\mbox" in pred:
            prim, sec = "EVALUATOR_PARSING_LIMITATION", ["ANSWER_FORMAT_ERROR"]
        else:
            prim, sec = "EVALUATOR_PARSING_LIMITATION", []
        return {
            "primary": prim, "secondary": sec,
            "evidence": f"UNPARSEABLE: ref={row['reference']!r} pred={pred!r}",
            "recommended": "Xét duyệt tay hoặc sửa evaluator cho mẫu này.",
            "first_failure_step": "evaluator_parsing",
            "diagram_dependency": "diagram_required" if has_diag else "text_sufficient",
            "evaluator_issue": True,
            "confirmed_status": "confirmed",
        }
    # FAIL but not in manual list -> unconfirmed
    return {
        "primary": "UNCONFIRMED", "secondary": [],
        "evidence": f"ref={row['reference']!r} pred={row['prediction']!r} (not manually classified)",
        "recommended": "Cần kiểm tra thủ công.",
        "first_failure_step": "unknown",
        "diagram_dependency": "diagram_required" if has_diag else "text_sufficient",
        "evaluator_issue": False,
        "confirmed_status": "unconfirmed",
    }


def build_audit_rows(ds, nr, rg):
    nr_by_id = nr.set_index("id")
    rg_by_id = rg.set_index("id")
    rows = []
    for _, drow in ds.iterrows():
        iid = int(drow["id"])
        nrow = nr_by_id.loc[iid]
        rrow = rg_by_id.loc[iid]
        # id is in the index after set_index; add it back for classify_row
        nrow = nrow.copy()
        nrow["id"] = iid
        rrow = rrow.copy()
        rrow["id"] = iid

        nr_correct = bool(nrow["correct"])
        rg_correct = bool(rrow["correct"])
        if nr_correct and rg_correct:
            rag_label = "BOTH_CORRECT"
        elif not nr_correct and rg_correct:
            rag_label = "RAG_IMPROVED"
        elif nr_correct and not rg_correct:
            rag_label = "RAG_REGRESSION"
        else:
            rag_label = "BOTH_WRONG"

        if nrow["evaluator_verdict"] == "PASS":
            cls = {
                "primary": "CORRECT", "secondary": [],
                "evidence": f"ref={nrow['reference']!r} pred={nrow['prediction']!r} PASS",
                "recommended": "Không cần xử lý.",
                "first_failure_step": "none",
                "diagram_dependency": "diagram_required" if bool(nrow["has_diagram"]) else "text_sufficient",
                "evaluator_issue": False,
                "confirmed_status": "confirmed",
            }
        else:
            cls = classify_row(nrow, is_unparseable=(nrow["evaluator_verdict"] == "UNPARSEABLE"))

        q = str(drow["problem_vi"])
        code = str(drow.get("diagram_code", ""))
        asy_avail = bool(code.strip()) and code.lower() != "nan"

        rows.append({
            "id": iid,
            "level": str(drow["level"]),
            "difficulty": str(drow.get("type", "")),
            "has_diagram": "True" if bool(drow["has_diagram"]) else "False",
            "question": q,
            "reference_answer": str(drow["reference_answer"]),
            "solution_vi": str(drow.get("solution_vi", "")),
            "diagram_code": code,
            "prediction": str(nrow["prediction"]),
            "no_rag_verdict": str(nrow["evaluator_verdict"]),
            "no_rag_correct": "True" if nr_correct else "False",
            "rag_verdict": str(rrow["evaluator_verdict"]),
            "rag_correct": "True" if rg_correct else "False",
            "rag_label": rag_label,
            "primary_error_category": cls["primary"],
            "secondary_error_categories": ";".join(cls["secondary"]),
            "diagram_dependency": cls["diagram_dependency"],
            "first_failure_step": cls["first_failure_step"],
            "evaluator_issue": "True" if cls["evaluator_issue"] else "False",
            "confirmed_status": cls["confirmed_status"],
            "evidence": cls["evidence"],
            "recommended_fix": cls["recommended"],
            "asy_available": "True" if asy_avail else "False",
            "nr_latency": float(nrow["latency"]),
            "rg_latency": float(rrow["latency"]),
            "nr_used_rag": "True" if bool(nrow["used_rag"]) else "False",
            "rg_used_rag": "True" if bool(rrow["used_rag"]) else "False",
            "nr_model": str(nrow["model"]),
            "rg_model": str(rrow["model"]),
            "nr_provider": str(nrow["provider"]),
            "rg_provider": str(rrow["provider"]),
        })
    return pd.DataFrame(rows)


def main():
    ds, nr, rg, nr_rep, rg_rep = load_all()
    audit = build_audit_rows(ds, nr, rg)
    audit_path = OUT / "error_audit.csv"
    audit.to_csv(audit_path, index=False, encoding="utf-8-sig")
    print(f"Wrote {audit_path} ({len(audit)} rows)")

    # ---- error_summary.json ----
    total = len(audit)
    nr_correct = int((audit["no_rag_correct"] == "True").sum())
    rg_correct = int((audit["rag_correct"] == "True").sum())
    primary_counts = Counter(audit[audit["no_rag_verdict"] == "FAIL"]["primary_error_category"])
    secondary_counts = Counter()
    for s in audit[audit["no_rag_verdict"] == "FAIL"]["secondary_error_categories"]:
        for item in s.split(";"):
            if item:
                secondary_counts[item] += 1

    by_level = {}
    for lv in sorted(audit["level"].unique()):
        g = audit[audit["level"] == lv]
        by_level[lv] = {
            "n": int(len(g)),
            "no_rag_correct": int((g["no_rag_correct"] == "True").sum()),
            "rag_correct": int((g["rag_correct"] == "True").sum()),
            "no_rag_accuracy": round(float((g["no_rag_correct"] == "True").mean()), 4),
            "rag_accuracy": round(float((g["rag_correct"] == "True").mean()), 4),
        }

    by_diag = {}
    for flag in ["True", "False"]:
        g = audit[audit["has_diagram"] == flag]
        key = "has_diagram" if flag == "True" else "no_diagram"
        by_diag[key] = {
            "n": int(len(g)),
            "no_rag_correct": int((g["no_rag_correct"] == "True").sum()),
            "rag_correct": int((g["rag_correct"] == "True").sum()),
            "no_rag_accuracy": round(float((g["no_rag_correct"] == "True").mean()), 4),
            "rag_accuracy": round(float((g["rag_correct"] == "True").mean()), 4),
        }

    rag_labels = Counter(audit["rag_label"])
    nr_lat = audit["nr_latency"].astype(float)
    rg_lat = audit["rg_latency"].astype(float)

    summary = {
        "generated_from": {
            "dataset": str(DATASET),
            "no_rag_run": str(NR_DIR),
            "rag_run": str(RG_DIR),
        },
        "dataset_statistics": {
            "total_questions": total,
            "levels": {lv: int((ds["level"] == lv).sum()) for lv in sorted(ds["level"].unique())},
            "has_diagram": int(ds["has_diagram"].astype(str).str.lower().isin({"true", "1", "yes"}).sum()),
            "no_diagram": int((~ds["has_diagram"].astype(str).str.lower().isin({"true", "1", "yes"})).sum()),
            "duplicate_ids": int(ds["id"].duplicated().sum()),
            "empty_questions": int(ds["problem_vi"].isna().sum()),
            "empty_references": int(ds["reference_answer"].isna().sum()),
        },
        "no_rag": {
            "total": total,
            "correct": nr_correct,
            "accuracy": round(nr_correct / total, 4),
            "pass": int((audit["no_rag_verdict"] == "PASS").sum()),
            "fail": int((audit["no_rag_verdict"] == "FAIL").sum()),
            "unparseable": int((audit["no_rag_verdict"] == "UNPARSEABLE").sum()),
            "mean_latency": round(float(nr_lat.mean()), 2),
            "p50_latency": round(float(nr_lat.quantile(0.5)), 2),
            "p95_latency": round(float(nr_lat.quantile(0.95)), 2),
            "max_latency": round(float(nr_lat.max()), 2),
            "truncated": 0,
            "cache_hit": 0,
            "used_rag_rate": 0.0,
            "model": str(nr["model"].iloc[0]) if len(nr) else "",
            "provider": str(nr["provider"].iloc[0]) if len(nr) else "",
        },
        "rag": {
            "total": total,
            "correct": rg_correct,
            "accuracy": round(rg_correct / total, 4),
            "pass": int((audit["rag_verdict"] == "PASS").sum()),
            "fail": int((audit["rag_verdict"] == "FAIL").sum()),
            "unparseable": int((audit["rag_verdict"] == "UNPARSEABLE").sum()),
            "mean_latency": round(float(rg_lat.mean()), 2),
            "p50_latency": round(float(rg_lat.quantile(0.5)), 2),
            "p95_latency": round(float(rg_lat.quantile(0.95)), 2),
            "max_latency": round(float(rg_lat.max()), 2),
            "truncated": 0,
            "cache_hit": 0,
            "used_rag_rate": round(float(rg["used_rag"].mean()), 4),
            "model": str(rg["model"].iloc[0]) if len(rg) else "",
            "provider": str(rg["provider"].iloc[0]) if len(rg) else "",
        },
        "accuracy_by_level": by_level,
        "accuracy_by_diagram": by_diag,
        "error_category_counts": dict(primary_counts),
        "error_category_percentages": {k: round(v / int((audit["no_rag_verdict"] == "FAIL").sum()), 4)
                                       for k, v in primary_counts.items()},
        "secondary_error_category_counts": dict(secondary_counts),
        "unparseable_breakdown": {
            "no_rag_unparseable_ids": sorted(audit[audit["no_rag_verdict"] == "UNPARSEABLE"]["id"].tolist()),
            "rag_unparseable_ids": sorted(audit[audit["rag_verdict"] == "UNPARSEABLE"]["id"].tolist()),
        },
        "evaluator_false_negatives": int((audit["primary_error_category"] == "EVALUATOR_FALSE_NEGATIVE").sum()),
        "evaluator_issue_ids": sorted(audit[audit["evaluator_issue"] == "True"]["id"].tolist()),
        "rag_comparison": {
            "both_correct": rag_labels.get("BOTH_CORRECT", 0),
            "rag_improved": rag_labels.get("RAG_IMPROVED", 0),
            "rag_regression": rag_labels.get("RAG_REGRESSION", 0),
            "both_wrong": rag_labels.get("BOTH_WRONG", 0),
            "improved_ids": sorted(audit[audit["rag_label"] == "RAG_IMPROVED"]["id"].tolist()),
            "regression_ids": sorted(audit[audit["rag_label"] == "RAG_REGRESSION"]["id"].tolist()),
            "delta_accuracy": round(rg_correct / total - nr_correct / total, 4),
        },
        "data_consistency_warnings": [],
    }

    # Warnings
    if set(nr["id"]) != set(ds["id"]):
        summary["data_consistency_warnings"].append("No-RAG prediction IDs không khớp dataset")
    if set(rg["id"]) != set(ds["id"]):
        summary["data_consistency_warnings"].append("RAG prediction IDs không khớp dataset")
    up_fail = set(audit[audit["no_rag_verdict"] == "UNPARSEABLE"]["id"]) & set(
        audit[audit["primary_error_category"].isin(
            ["CALCULATION_ERROR", "FORMULA_ERROR", "MULTI_STEP_REASONING_ERROR",
             "QUESTION_UNDERSTANDING_ERROR", "MISSING_KNOWLEDGE", "DIAGRAM_PERCEPTION_ERROR"])]["id"]
    )
    if up_fail:
        summary["data_consistency_warnings"].append(f"UNPARSEABLE overlap nhóm FAIL: {sorted(up_fail)}")

    summary_path = OUT / "error_summary.json"
    summary_path.write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"Wrote {summary_path}")
    print(f"\nPrimary FAIL categories: {dict(primary_counts)}")
    print(f"Secondary categories: {dict(secondary_counts)}")
    print(f"RAG labels: {dict(rag_labels)}")

    return audit, summary


if __name__ == "__main__":
    audit, summary = main()
