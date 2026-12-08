"""Summarize geometry_trace column from an evaluate_rag predictions CSV."""
from __future__ import annotations
import argparse, json
import pandas as pd

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--csv', required=True)
    args = ap.parse_args()
    df = pd.read_csv(args.csv)
    if 'geometry_trace' not in df.columns:
        print('NO geometry_trace column (old run).')
        return
    traces = []
    for _, r in df.iterrows():
        raw = r.get('geometry_trace')
        try:
            t = json.loads(raw) if isinstance(raw, str) and raw.strip() else {}
        except Exception:
            t = {}
        t['question_id'] = int(r['id'])
        traces.append(t)
    tdf = pd.DataFrame(traces)
    print('rows=', len(tdf))
    for col in ['geometry_detected','solver_executed','solver_status','verifier_status','solver_promoted','final_source']:
        if col in tdf.columns:
            print('\n==', col)
            print(tdf[col].fillna('NA').value_counts().to_dict())
    if 'geometry_detected' in tdf.columns:
        gd = tdf[tdf['geometry_detected'] == True]
        print('\ngeometry_detected=', len(gd))
        if len(gd):
            print('solved=', int((gd.get('solver_status')=='solved').sum()) if 'solver_status' in gd else 'NA')
            print('verified=', int((gd.get('verifier_status')=='VERIFIED').sum()) if 'verifier_status' in gd else 'NA')
            print('promoted=', int((gd.get('solver_promoted')==True).sum()) if 'solver_promoted' in gd else 'NA')

if __name__ == '__main__':
    main()
