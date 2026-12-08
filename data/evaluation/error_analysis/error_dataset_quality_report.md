# Error Dataset Quality Report — TASK 07.2

## Scope
- Dataset: `data/evaluation/error_analysis/error_dataset.csv`
- Source run: `data/evaluation/runs/task06_trace_norag_nocache_20261208/predictions.csv`
- Official dataset: `data/evaluation/rag_eval_geometry.csv`
- Validator: `scripts/validate_error_dataset.py`
- Builder: `scripts/build_task072_error_dataset.py`

## Result
- **PASS** — validator exit code 0.
- Message: `PASS: error dataset is valid (64 rows, schema, taxonomy, evidence, references)`

## Checks performed

| Check | Result | Detail |
|---|---|---|
| File exists | PASS | `error_dataset.csv` present |
| Required schema columns | PASS | 23 required columns present |
| Row count | PASS | 64 rows = 59 FAIL + 5 UNPARSEABLE |
| Duplicate `question_id` | PASS | 0 duplicates |
| ID set matches official non-PASS set | PASS | exact match to TASK 06 run non-PASS IDs |
| Missing question/reference/output | PASS | no empty required field |
| Reference integrity vs dataset | PASS | `question` and `reference_answer` match `rag_eval_geometry.csv` by ID |
| Correct answer integrity | PASS | `correct_answer == reference_answer` for all 64 rows |
| Prediction/output integrity vs run | PASS | `extracted_answer`, `model_output`, verdict match run predictions |
| Verdict values | PASS | only `FAIL`, `UNPARSEABLE` |
| Primary taxonomy labels | PASS | all in allowed taxonomy |
| Secondary taxonomy labels | PASS | all in allowed taxonomy or `none` |
| Confidence values | PASS | only `HIGH`, `MEDIUM`, `LOW` |
| Help/flag fields | PASS | `solver_can_help/sympy_can_verify/rag_can_help` in {YES,NO,PARTIAL}; booleans in {YES,NO} |
| Evidence source | PASS | each row points to `predictions.csv#id=<question_id>` in official run |

## Coverage summary

| Metric | Value |
|---|---:|
| Rows | 64 |
| FAIL | 59 |
| UNPARSEABLE | 5 |
| Unique question IDs | 64 |
| Missing question | 0 |
| Missing reference answer | 0 |
| Missing evidence source | 0 |
| Invalid verdict | 0 |
| Invalid taxonomy label | 0 |
| Duplicate ID | 0 |
| `UNKNOWN` primary error | 0 |
| Confidence HIGH / MEDIUM / LOW | 33 / 31 / 0 |

## Notes / limits
- Labels are **manual, evidence-based** from the saved TASK 06 question/reference/model output/trace; they are not automatic ground truth.
- 29/64 rows are diagram-dependent. Because the run artifacts do not include rendered diagram images in this audit, diagram-related labels are kept only where the model output and question text give sufficient evidence; otherwise confidence is `MEDIUM`.
- No reference answer, benchmark question, evaluator equivalence, solver, or prompt was changed.
- The two evaluator false negatives (`3005`, `3434`, percent normalization) are intentionally labeled as `evaluator_issue` (system), not model reasoning errors.
