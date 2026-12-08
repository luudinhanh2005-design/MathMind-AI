"""Offline rescoring tool (TASK 05).
Reads existing predictions CSV, keeps raw answers unchanged, re-scores with current evaluator.
"""
from __future__ import annotations
import argparse, json
import pandas as pd
from answer_equivalence import compare_answers, legacy_answers_equivalent

def rescore(csv_path: str, out_csv: str) -> dict:
    df = pd.read_csv(csv_path)
    rows = []
    changed = []
    for _, r in df.iterrows():
        pred = str(r.get("prediction", "") or "")
        ref = str(r.get("reference", "") or "")
        old = str(r.get("evaluator_verdict", "") or "")
        new = compare_answers(pred, ref)
        new_v = new["verdict"]
        rows.append({
            "question_id": int(r["id"]),
            "level": r.get("level", ""),
            "old_status": old,
            "new_status": new_v,
            "changed": old != new_v,
            "old_method": r.get("evaluator_method", ""),
            "new_method": new["method"],
            "reference": ref,
            "prediction": pred,
            "new_detail": json.dumps(new.get("detail", {}), ensure_ascii=False, default=str)[:1000],
        })
        if old != new_v:
            changed.append(rows[-1])
    out = pd.DataFrame(rows)
    out.to_csv(out_csv, index=False, encoding="utf-8-sig")
    summary = {
        "input": csv_path,
        "n": len(out),
        "old_pass": int((out["old_status"]=="PASS").sum()),
        "new_pass": int((out["new_status"]=="PASS").sum()),
        "old_fail": int((out["old_status"]=="FAIL").sum()),
        "new_fail": int((out["new_status"]=="FAIL").sum()),
        "old_unparseable": int((out["old_status"]=="UNPARSEABLE").sum()),
        "new_unparseable": int((out["new_status"]=="UNPARSEABLE").sum()),
        "changed": len(changed),
        "changed_rows": changed,
    }
    return summary

if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--csv", required=True)
    ap.add_argument("--out", required=True)
    args = ap.parse_args()
    s = rescore(args.csv, args.out)
    print(json.dumps({k:v for k,v in s.items() if k!="changed_rows"}, ensure_ascii=False, indent=2))
    for r in s["changed_rows"]:
        print("CHANGED", r["question_id"], r["old_status"], "->", r["new_status"], "| ref=", str(r["reference"])[:60], "| pred=", str(r["prediction"])[:60])
