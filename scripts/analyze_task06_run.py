"""Analyze TASK 06 run: solver contribution + root-cause templates."""
from __future__ import annotations
import argparse, json, os
import pandas as pd

def load_trace(raw):
    if isinstance(raw, dict):
        return raw
    if isinstance(raw, str) and raw.strip():
        try:
            return json.loads(raw)
        except Exception:
            return {}
    return {}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--run-dir', required=True)
    ap.add_argument('--out-dir', required=True)
    args = ap.parse_args()
    pred_path = os.path.join(args.run_dir, 'predictions.csv')
    df = pd.read_csv(pred_path)
    os.makedirs(args.out_dir, exist_ok=True)

    rows = []
    for _, r in df.iterrows():
        t = load_trace(r.get('geometry_trace'))
        rows.append({
            'question_id': int(r['id']),
            'level': r.get('level',''),
            'has_diagram': r.get('has_diagram',''),
            'question_type_trace': t.get('question_type',''),
            'target_relation': t.get('target_relation',''),
            'target_confidence': t.get('target_confidence',''),
            'solver_eligible': t.get('solver_eligible',''),
            'eligibility_reason': t.get('eligibility_reason',''),
            'solver_invoked': bool(t.get('solver_executed')),
            'solver_method': t.get('selected_solver',''),
            'solver_status': t.get('solver_status',''),
            'solver_answer': t.get('solver_result',''),
            'verifier_status_trace': t.get('verifier_status',''),
            'verifier_reason': t.get('verifier_reason',''),
            'promoted': bool(t.get('solver_promoted')),
            'final_source': t.get('final_source',''),
            'fallback_reason': t.get('fallback_reason',''),
            'model_final_answer': r.get('prediction',''),
            'expected_answer': r.get('reference',''),
            'benchmark_status': r.get('evaluator_verdict',''),
            'evaluator_method': r.get('evaluator_method',''),
            'latency': r.get('latency',''),
            'trace_elapsed_ms': t.get('elapsed_ms',''),
            'question_text': str(r.get('question',''))[:500],
        })
    out = pd.DataFrame(rows)
    out.to_csv(os.path.join(args.out_dir,'02_question_solver_contribution.csv'), index=False, encoding='utf-8-sig')

    # summary
    summary = {
        'total': len(out),
        'geometry_detected': int((out['question_type_trace']=='geometry').sum()),
        'solver_invoked': int(out['solver_invoked'].sum()),
        'solver_eligible_true': int((out['solver_eligible']==True).sum()),
        'solver_solved': int((out['solver_status']=='solved').sum()),
        'solver_not_solved': int(out['solver_invoked'].sum() - (out['solver_status']=='solved').sum()),
        'verifier_verified': int((out['verifier_status_trace']=='VERIFIED').sum()),
        'verifier_failed': int((out['verifier_status_trace']=='FAILED').sum()),
        'verifier_unverified': int((out['verifier_status_trace']=='UNVERIFIED').sum()),
        'promoted': int(out['promoted'].sum()),
        'not_promoted': int((~out['promoted']).sum()),
        'pass': int((out['benchmark_status']=='PASS').sum()),
        'fail': int((out['benchmark_status']=='FAIL').sum()),
        'unparseable': int((out['benchmark_status']=='UNPARSEABLE').sum()),
    }
    # by level
    by_level = {}
    for lv in ['Level 1','Level 2','Level 3','Level 4','Level 5']:
        d = out[out['level']==lv]
        by_level[lv] = {
            'n': len(d),
            'pass': int((d['benchmark_status']=='PASS').sum()),
            'solver_invoked': int(d['solver_invoked'].sum()),
            'solved': int((d['solver_status']=='solved').sum()),
            'verified': int((d['verifier_status_trace']=='VERIFIED').sum()),
            'promoted': int(d['promoted'].sum()),
        }
    summary['by_level'] = by_level

    # special cases
    summary['special_cases'] = {
        'solved_but_benchmark_fail': out[(out['solver_status']=='solved') & (out['benchmark_status']=='FAIL')]['question_id'].tolist(),
        'verified_but_benchmark_fail': out[(out['verifier_status_trace']=='VERIFIED') & (out['benchmark_status']=='FAIL')]['question_id'].tolist(),
        'verified_but_not_promoted': out[(out['verifier_status_trace']=='VERIFIED') & (~out['promoted'])]['question_id'].tolist(),
        'promoted_but_benchmark_fail': out[(out['promoted']) & (out['benchmark_status']=='FAIL')]['question_id'].tolist(),
        'abstained_but_model_correct': out[(out['solver_invoked']) & (out['solver_status']!='solved') & (out['benchmark_status']=='PASS')]['question_id'].tolist(),
        'not_invoked_but_model_correct': out[(~out['solver_invoked']) & (out['benchmark_status']=='PASS')]['question_id'].tolist(),
        'promoted_and_pass': out[(out['promoted']) & (out['benchmark_status']=='PASS')]['question_id'].tolist(),
        'promoted_and_fail': out[(out['promoted']) & (out['benchmark_status']=='FAIL')]['question_id'].tolist(),
    }
    with open(os.path.join(args.out_dir,'02_solver_trace_summary.json'),'w',encoding='utf-8') as f:
        json.dump(summary, f, ensure_ascii=False, indent=2)
    print(json.dumps(summary, ensure_ascii=False, indent=2))

    # root-cause templates
    fail = out[out['benchmark_status']=='FAIL'].copy()
    fail['error_category']=''
    fail['root_cause']=''
    fail['used_geometry_solver']=fail['solver_invoked']
    fail['trace_status']=fail['solver_status']
    fail['fix_direction']=''
    fail[['question_id','level','expected_answer','model_final_answer','error_category','used_geometry_solver','trace_status','root_cause','fix_direction','solver_method','verifier_status_trace','promoted']].to_csv(os.path.join(args.out_dir,'04_fail_root_cause.csv'), index=False, encoding='utf-8-sig')
    unp = out[out['benchmark_status']=='UNPARSEABLE'].copy()
    unp['unparseable_reason']=''
    unp['evidence']=''
    unp[['question_id','level','expected_answer','model_final_answer','unparseable_reason','evidence','solver_invoked','solver_status','promoted','question_text']].to_csv(os.path.join(args.out_dir,'03_unparseable_root_cause.csv'), index=False, encoding='utf-8-sig')
    print('wrote templates')

if __name__=='__main__':
    main()
