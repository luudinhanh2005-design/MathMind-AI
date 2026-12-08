# 22 — Sampling Stability (TASK 07.2, Phase 6 rút gọn)

## 1. Phạm vi
Phase 6 thực hiện theo đúng giới hạn spec TASK 07.2:
- Đối chiếu TASK 07.1 (temperature 0.2).
- Chạy 3 lần temperature 0 trên subset 20 câu TASK 07.1.
- Giữ nguyên model, prompt, dataset, evaluator, Solver OFF.
- Ghi rõ sampling parameters và seed.
- **Không chạy CPU comparison.** (CPU repeat01/02 tồn tại từ công việc trước nhưng không thuộc phase này và không đủ 3 repeat.)

## 2. Cấu hình

| Tham số | Giá trị |
|---|---|
| Dataset | `reports/geometry_task06/ab_subset_20.csv` (20 câu) |
| Model | `Qwen3-4B-math-v5-merged-Q4_K_M.gguf` (SHA256 `cbae94b4...`) |
| Evaluator | `answer_equivalence.py` hiện tại |
| Solver | OFF |
| RAG/Cache | OFF / OFF |
| Workers | 1 |
| Seed | 42 |
| Greedy payload | `temperature=0.0, top_p=0.9, top_k=20, min_p=0.05, repeat_penalty=1.0, max_tokens=1536, seed=42` |
| Server defaults kế thừa | `repeat_last_n=64, presence_penalty=0.0, frequency_penalty=0.0` (được ghi rõ) |

## 3. Kết quả

| Group | Runs | Accuracy từng run | Mean | Sample std | Range | Verdict stable | Exact output stable |
|---|---|---:|---:|---:|---:|---:|---:|
| B — temp 0.2, GPU (TASK 07.1) | task071_repeat01/02/03 | 55 / 50 / 50% | 51.67% | 2.89 pp | 5.00 pp | 18/20 | 18/20 |
| A — temp 0, GPU (TASK 07.2) | task072_greedy_repeat01/02/03 | 35 / 35 / 35% | 35.00% | 0.00 pp | 0.00 pp | 20/20 | 18/20 |

Nguồn: `11_sampling_determinism_comparison.csv`, `_determinism_summary.json`, manifests.

## 4. So sánh A vs B

- Câu verdict bất định (B): `3053`, `3375`.
- Câu output bất định nhưng verdict không đổi (A): `3158`, `3375`.
- B pass-majority only: `2996, 3067, 3259, 3397` (4 câu).
- A pass-majority only: `3175` (1 câu).
- McNemar exact (discordant 4 vs 1, n=20): **p = 0.375** — chưa có ý nghĩa thống kê.

## 5. Diễn giải

1. **Sampling đã được chuẩn hoá ở mức payload** cho A: seed/temp/top_p/top_k/min_p/repeat_penalty/max_tokens được gửi tường minh.
2. **Temperature 0 không cho bit-identical output trên GPU**: 2/20 câu vẫn đổi output.
3. **Greedy ổn định verdict hơn nhưng kém accuracy hơn** trên subset này; đây là mode-collapse, không phải cải thiện.
4. **Benchmark tin cậy cần mean ± range/stability**, không phải một con số đơn.

## 6. Kết luận vận hành
- Regime khuyến nghị cho benchmark accuracy: **temp 0.2 + seed 42 + 3 repeats + majority/range**.
- Regime khuyến nghị cho debug tái lập: **temp 0** nhưng phải ghi rõ là deterministic regime, không phải accuracy regime.
- Không suy diễn cải tiến < 5 pp trên 20 câu là có ý nghĩa.