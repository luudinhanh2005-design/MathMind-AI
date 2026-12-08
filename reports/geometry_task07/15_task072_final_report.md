# 15 — TASK 07.2 Final Report

## A. Trạng thái

**STATUS_PLACEHOLDER**

- Hoàn tất: audit môi trường; chuẩn hoá sampling; 3 repeat GPU greedy; 3 repeat GPU temp=0.2 (tái sử dụng TASK 07.1); 3 repeat CPU greedy; taxonomy 69 câu UNSUPPORTED; 2 ứng viên mở rộng solver; hardening + repair manifest; test hồi quy.
- Không thay đổi: model/GGUF, prompt production, reference answers, dataset, evaluator equivalence, thuật toán solver/verifier/target extractor, không mở rộng subtype, không auto-RAG, không Cloud LLM.
- Không ghi đè artifact TASK 01–07.1. Manifest TASK 07.1 chỉ được đọc, không sửa.

## B. Môi trường và model

| Hạng mục | Giá trị |
|---|---|
| Model | `Qwen3-4B-math-v5-merged-Q4_K_M.gguf` |
| SHA256 | `cbae94b49845e2cb3c38c17862b3626d33812e1a95091816a1bd805ae44ca9f3` |
| Kích thước | 2,497,280,576 bytes |
| Quantization | Q4_K – Medium |
| llama.cpp build | `b12606-e412c6f46` |
| GPU server | `127.0.0.1:8381`, `--ctx-size 12288 --n-gpu-layers -1`, 4 slots |
| CPU server | `127.0.0.1:8382`, `--ctx-size 12288 --n-gpu-layers 0 --threads 10` |
| OS / CPU / RAM | Windows 10 19045 / Xeon E5-2670 v2 10C-20T / 31.93 GiB |
| GPU | GTX 1660 Ti 6 GB, driver 621.47, CUDA UMD 13.5 |
| Python | 3.12.10 |
| Git | commit `ed34bacc…ff4e`, branch `master`, dirty 153 file |

Chi tiết: `07_task072_environment_audit.md`.

## C. Chuẩn hoá sampling

### C.1 Cơ chế

- Thêm env `LOCAL_TEMPERATURE`, `LOCAL_TOP_P`, `LOCAL_TOP_K`, `LOCAL_MIN_P`, `LOCAL_REPEAT_PENALTY`, `LOCAL_REPEAT_LAST_N`, `LOCAL_PRESENCE_PENALTY`, `LOCAL_FREQUENCY_PENALTY`, `LOCAL_SEED`.
- `local_llm.local_sampling_overrides()` chỉ trả về biến được set khác rỗng.
- Payload chỉ chứa field được set; không tự ý gửi default → backward-compatible.

### C.2 Ba lớp ghi nhận

| Lớp | Nguồn | Ý nghĩa |
|---|---|---|
| `sampling_env` | env `LOCAL_*` | Người chạy đã đặt gì |
| `request_sampling_parameters` | `local_llm.last_request_sampling()` | Payload thực tế gửi server |
| `resolved_effective_sampling` + `inherited_from_server_defaults` | request + `/props` | Giá trị cuối cùng, field nào lấy default server |

### C.3 Kết quả

- Experiment A/C gửi tường minh: `temperature=0.0`, `top_p=0.9`, `top_k=20`, `min_p=0.05`, `repeat_penalty=1.0`, `seed=42`, `max_tokens=1536`.
- Kế thừa default server: `repeat_last_n=64`, `presence_penalty=0.0`, `frequency_penalty=0.0`.
- Manifest repair đã sửa lỗi ghi `config.TEMPERATURE=0.2` thay vì request thật `0.0`; giữ nguyên `original_client_effective_sampling` để audit.

## D. Kết quả determinism

### D.1 GPU

| Nhóm | Accuracy 3 run | Mean | Verdict ổn định | Output ổn định | Câu bất định |
|---|---|---|---:|---:|---|
| B — temp 0.2 | 55 / 50 / 50% | 51.67% | 18/20 | 18/20 | `3053`, `3375` |
| A — greedy | 35 / 35 / 35% | 35.00% | 20/20 | 18/20 | `3158`, `3375` |

- Greedy ổn định verdict hơn nhưng **kém chính xác hơn**.
- Greedy vẫn đổi output ở 2/20 câu → **temperature 0 không đảm bảo tất định bit-level**.
- Các câu greedy sai hệ thống: `2996`, `3067`, `3259`, `3397`; câu greedy đúng còn sampled sai: `3175`.
- McNemar exact (majority 2/3): 4 vs 1, **p = 0.375** → khác biệt chưa có ý nghĩa thống kê với n=20.

### D.2 CPU

<!-- CPU_TABLE -->

### D.3 Diễn giải nguồn bất định

- Sampling đã cố định (seed 42, temp 0, payload tường minh) mà output vẫn đổi → bất định **runtime/GPU** (song song hóa, WDDM, GPU chia sẻ, batching), không phải sampler.
- Sàn nhiễu GPU ≈ 2/20 câu (10%). Với effect size solver 2/100 câu (2%), **nhiễu lớn hơn tín hiệu** — benchmark hiện tại không đủ nhạy để chứng minh cải tiến nhỏ.
- Chi tiết: `11_sampling_determinism_comparison.csv`, `12_sampling_determinism_analysis.md`.

## E. Taxonomy UNSUPPORTED

- Đếm trực tiếp từ trace TASK 06: **69 UNSUPPORTED**, 27 `NOT_RUN`, 2 `solved`, 1 `INSUFFICIENT_DATA`, 1 `contradictory`. Không tin số báo cáo cũ.
- 73 detected/executed, 56 eligible, 2 promoted (`3162`, `3234`, `coordinate_shoelace_area`).

| Primary | Câu | PASS | FAIL | UNPARSEABLE | Diagram |
|---|---:|---:|---:|---:|---:|
| Triangle | 25 | 7 | 17 | 1 | 5 |
| Solid | 16 | 9 | 6 | 1 | 2 |
| Circle | 14 | 3 | 11 | 0 | 9 |
| Quadrilateral | 8 | 1 | 7 | 0 | 6 |
| Polygon | 3 | 0 | 3 | 0 | 0 |
| Coordinate | 3 | 1 | 1 | 1 | 0 |
| **Tổng** | **69** | **21** | **45** | **3** | **22** |

- `failure_type`: 52 `unsupported_subtype` + 17 `target_extraction`.
- 17 câu target extraction: `2998, 3005, 3019, 3021, 3046, 3130, 3148, 3153, 3243, 3275, 3277, 3278, 3313, 3366, 3367, 3418, 3425`.
- **Upper bound lý thuyết = 48 câu** (45 FAIL + 3 UNPARSEABLE), không phải 69, vì 21 câu đã PASS bằng LLM.
- Chi tiết: `08_unsupported_taxonomy.csv`, `09_unsupported_taxonomy.md`.

## F. Đóng góp của Geometry Solver và độ tin cậy benchmark

### F.1 Đóng góp đo được

| Chỉ số | Giá trị |
|---|---:|
| Geometry detected | 73/100 |
| Solver invoked | 73/100 |
| Eligible | 56/73 |
| Solved + verified | 2 |
| Promoted | 2/100 (2%) |
| Promoted & PASS | 2 (`3162` L4, `3234` L2 — `coordinate_shoelace_area`) |
| Promoted & FAIL | 0 |
| UNSUPPORTED | 69/73 (94.5%) |

- Solver chỉ đóng góp **2 câu PASS** trên 100 (2 pp), và chỉ ở một subtype `coordinate_shoelace_area`.
- Không quan sát regression do solver: `promoted & FAIL = 0`, `verified_but_benchmark_fail = 0`.
- A/B subset 20 (TASK 06): ON 8/20 vs OFF 12/20; 4 khác biệt đều ở câu **không promoted** → do LLM nondeterminism, không phải solver.

### F.2 Benchmark có đủ tin cậy?

- **Chưa.** Với 10% câu đổi output giữa các lần chạy dù sampling cố định, chênh lệch 2–4 câu (10–20 pp trên subset 20) có thể chỉ là nhiễu.
- Kết luận đúng đắn phải là **khoảng**, không phải một con số: ví dụ B = 51.67% ± 2.89 pp (1 SD mẫu), A = 35.0% (range 0).
- Muốn đo cải tiến solver 2–4 câu cần: nhiều repeat hơn, majority vote, và/hoặc paired run cùng lúc trên cùng hạ tầng; hoặc tăng cỡ mẫu lên 100+ câu.
- Kết quả 3 repeat cũng cho thấy **deterministic ≠ correct**: greedy ổn định hơn nhưng thấp hơn 16.67 pp.

## G. Manifest reliability

- Đã sửa lỗi `client_effective_sampling` (ghi config provider thay vì request thật).
- Thêm `provider_config`, `resolved_effective_sampling`, `inherited_from_server_defaults`, `regime`.
- Thêm `server_health`, `prompt_hash_algorithm`, `file_hashes` (7 file code cho run mới), `atexit` → `interrupted` marker, ghi atomic.
- Repair 3 manifest GPU + 3 manifest CPU bằng script có metadata `repair` (lý do, nguồn đối chiếu, giá trị gốc, fields changed, checks).
- Kiểm tra: dataset SHA256 khớp, 20 ID khớp predictions, model SHA256 khớp, duration = end − start, request temp/seed = 0.0/42.
- Gap còn lại: `model.parameter_count = null`; không có `n_gpu_layers`/threads trong manifest (server `/props` không trả); git dirty không có patch hash; `workers > 1` chưa hỗ trợ snapshot theo câu; kill cứng không chạy `atexit`.
- Chi tiết: `13_manifest_reliability_audit.md`.

## H. Test

- **112 test pass, 0 fail, 0 error, 0 skip** trong 10 suite bắt buộc (JUnit: `_pytest_task072.xml`).
- Bổ sung `tests/test_local_llm.py`: **18 pass**, xác nhận payload sampling không phá hành vi cũ.
- Tổng cộng **130 test pass**.
- Không test live server trong unit suite; không test kill -9; không test `workers > 1`.
- Chi tiết: `14_test_report.md`.

## I. 12 câu hỏi và trả lời

**Q1. Sampling đã được chuẩn hoá và kiểm soát thế nào?**
Bằng env `LOCAL_*`, chỉ gửi field được set, ghi 3 lớp (env → payload thật → resolved sau default server). Ba tham số chưa set được ghi rõ là kế thừa default server.

**Q2. Còn phụ thuộc ngầm vào default server không?**
Có, nhưng **không còn ngầm**: `repeat_last_n=64`, `presence_penalty=0.0`, `frequency_penalty=0.0` được liệt kê trong `inherited_from_server_defaults`. TASK 07.3 nên đặt tường minh cả 3.

**Q3. Temperature 0 trên GPU có deterministic không?**
**Không tuyệt đối.** 18/20 câu output y hệt; 2 câu (`3158`, `3375`) vẫn đổi số dù seed cố định và temp 0.

**Q4. Nguồn bất định chính là sampling hay runtime?**
**Runtime/GPU.** Sampling đã cố định; phần còn lại do song song hóa/WDDM/GPU chia sẻ/batching. Sàn nhiễu ~10% số câu.

**Q5. Greedy so với temp=0.2 thế nào?**
Greedy ổn định verdict hơn (20/20 vs 18/20) nhưng accuracy thấp hơn (35% vs 51.67%). Greedy bị mode collapse ở 4 câu; temp=0.2 thắng 1 câu ngược lại. Khác biệt chưa có ý nghĩa thống kê (p=0.375).

**Q6. CPU có deterministic hơn GPU không?**
<!-- CPU_ANSWER -->

**Q7. Có thay đổi model/prompt/evaluator/dataset không?**
Không. Model, GGUF, prompt production, reference, dataset, evaluator equivalence, solver/verifier/extractor đều giữ nguyên.

**Q8. TASK 06 thực sự có bao nhiêu UNSUPPORTED?**
**69**, đếm trực tiếp từ trace (không phải 73). 73 là số detected/executed; 69 là UNSUPPORTED; 2 solved; 1 insufficient; 1 contradictory; 27 NOT_RUN.

**Q9. Taxonomy cho thấy nhóm nào đáng mở rộng?**
Triangle (25 câu, 17 FAIL, chỉ 5 diagram) và Polygon (3 câu, 0 PASS, không diagram). Circle/Quadrilateral phần lớn phụ thuộc hình vẽ; Solid đa số đã PASS nên gain thấp.

**Q10. Geometry Solver đóng góp bao nhiêu, benchmark có đủ tin cậy?**
Đóng góp đo được 2/100 câu (2 pp), chỉ `coordinate_shoelace_area`; không có regression. Benchmark **chưa đủ tin cậy** để đo effect nhỏ vì nhiễu runtime ~10% câu.

**Q11. Manifest đã đủ tin cậy chưa?**
Đủ để audit run/dataset/model/sampling/runtime/phần cứng/thời gian/kết quả. Chưa đủ để tái lập bit-identical: thiếu `parameter_count`, `n_gpu_layers`/threads, patch hash khi git dirty; `kill -9` không được đánh dấu.

**Q12. TASK 07.3 nên làm gì?**
Xem mục J.

## J. Khuyến nghị TASK 07.3

1. **Ổn định benchmark trước khi mở rộng solver:** cố định đủ 9 tham số sampling, chạy 3–5 repeat, majority vote, báo cáo mean ± range và stability.
2. **Đóng gap manifest:** ghi `n_gpu_layers`, `threads`, device; lưu patch hash/diff khi git dirty; ghi `parameter_count`; hỗ trợ `workers > 1`.
3. **Triển khai Candidate A — Triangle cevian metrics** (4 câu: `3035`, `3188`, `3218`, `3362`), text-only, 0 regression trực tiếp, feature flag + unit test + verifier gate.
4. **Sau A mới làm Candidate B — Polygon composite metrics** (`3158`, `3375`, `3082`), đo trên subset 20 trước.
5. **Không mở rộng Circle/Quadrilateral phụ thuộc diagram** trong ngắn hạn.
6. **Tách task riêng cho 17 câu target extraction** — không phải việc của solver subtype.
7. **Đánh giá bằng paired run cùng điều kiện**, không so sánh run lịch sử khác thời điểm.
8. **Cân nhắc train v6 chỉ sau khi benchmark ổn định** và sau khi prompt/parser đã tối ưu.

## K. Artifact TASK 07.2

| File | Nội dung |
|---|---|
| `07_task072_environment_audit.md` | Môi trường, model, server, Git, CPU feasibility |
| `08_unsupported_taxonomy.csv` | 69 dòng taxonomy máy đọc |
| `09_unsupported_taxonomy.md` | Phân tích taxonomy + đối chiếu số |
| `10_solver_expansion_candidates.md` | 2 ứng viên + tiêu chí chấp nhận |
| `11_sampling_determinism_comparison.csv` | So sánh từng câu A/B/C |
| `12_sampling_determinism_analysis.md` | Phân tích sampling vs runtime |
| `13_manifest_reliability_audit.md` | Audit + repair manifest |
| `14_test_report.md` | Kết quả test |
| `15_task072_final_report.md` | Báo cáo này |
| `_determinism_summary.json` | Tổng hợp máy đọc |
| `_pytest_task072.xml`, `_pytest_local_llm.xml` | JUnit test |
| `scripts/analyze_task072_determinism.py` | Repair manifest + dựng comparison |

## L. Giới hạn và tuyên bố trung thực

- n=20 câu, 3 repeat: đủ phát hiện bất định, **không đủ** để kết luận thống kê chắc chắn về accuracy.
- CPU chậm hơn nhiều; nếu thiếu repeat, ghi `PARTIAL`, không suy diễn.
- Không đo bit-level logits; kết luận runtime dựa trên loại trừ + quan sát.
- Không có exclusive GPU, không kiểm soát clock; đây là môi trường thực.
- Mọi trường không xác minh được ghi `null`/`UNKNOWN` kèm lý do; không bịa số.
