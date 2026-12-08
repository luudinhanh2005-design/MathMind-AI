# 13 — Manifest Reliability Audit (TASK 07.2)

## 1. Phạm vi

- Audit 3 manifest TASK 07.1 (chỉ đọc, không sửa): `task071_repeat01/02/03_20261208`.
- Audit và chuẩn hoá manifest TASK 07.2:
  - GPU greedy: `task072_greedy_repeat01/02/03_20261208`.
  - CPU greedy: `task072_cpu_repeat01/02/03_20261208` (nếu hoàn tất; trạng thái thực tế ghi ở mục 6).
- Đối chiếu với `/props`, `/v1/models`, dataset thật, model SHA256, thời gian chạy, và JUnit test.
- Nguyên tắc: không bịa giá trị; trường không xác minh được để `null`/`UNKNOWN` kèm lý do.

## 2. So sánh schema

| Nhóm trường | TASK 07.1 | TASK 07.2 ban đầu | TASK 07.2 cuối |
|---|---|---|---|
| Run identity | `created_at_epoch` | `run_id`, start/end/duration/status | đầy đủ |
| Dataset | path + sha256 | thêm `question_count`, `question_ids` | đầy đủ |
| Model | path/name/server/size/mtime/sha256 | thêm quant/context | đầy đủ, trừ `parameter_count` |
| Code | `git_commit=unknown`, prompt_version | git commit/branch/dirty/files, prompt/evaluator hash | thêm `file_hashes` cho run dùng code mới |
| Runtime | `server_props` snapshot | build/endpoint/props | thêm `server_health` |
| Sampling | `temperature` (từ config), `local_seed_env` | client/request/server defaults | thêm provider_config, resolved, inherited, regime |
| Execution | — | workers, solver/RAG/cache flags | đầy đủ |
| Hardware | — | OS/CPU/RAM/GPU | đầy đủ |
| Integrity | ghi một lần | start → finalize, atomic write | thêm crash marker `interrupted` |

## 3. Lỗi phát hiện và cách sửa

### 3.1 `client_effective_sampling` ghi sai

- Manifest ban đầu ghi `temperature=0.2`, `max_tokens=3000` (lấy từ `config.TEMPERATURE` / `MAX_OUTPUT_TOKENS`).
- Request thực tế của Experiment A là `temperature=0.0`, `max_tokens=1536` (do `LOCAL_TEMPERATURE=0`, `LOCAL_MAX_NEW_TOKENS=1536`).
- Đây là lỗi đúng loại TASK 07.2 cần loại bỏ: **giá trị cấu hình provider không phải giá trị client gửi**.
- Sửa trong code: `evaluate_rag.py` truyền `client_sampling=effective_sampling()` vào manifest; `provider_config` được ghi riêng.
- Sửa cho manifest cũ: script `scripts/analyze_task072_determinism.py` tái tạo từ `sampling_env` + default của `local_llm`, đối chiếu với `request_sampling_parameters`.
- Kiểm tra: cả 3 run greedy đều có `checks.request_temperature_matches_reconstructed=true`, `top_p=true`, `max_tokens=true`.

### 3.2 Thiếu phân biệt “gửi tường minh” vs “default server”

- Client gửi tường minh: `temperature, top_p, top_k, min_p, repeat_penalty, seed`.
- Không gửi: `repeat_last_n, presence_penalty, frequency_penalty` → rơi về default server (`64, 0.0, 0.0`).
- Sửa: thêm `resolved_effective_sampling` và `inherited_from_server_defaults` ở finalize.
- Với Experiment A, `inherited_from_server_defaults = ["repeat_last_n", "presence_penalty", "frequency_penalty"]`; các tham số còn lại là explicit.
- Điều này đảm bảo không còn “silent dependence” khi đọc manifest.

### 3.3 `server_health` rỗng

- `_probe_server()` ban đầu chỉ gọi `/v1/models`, không gọi `/health`.
- Sửa: gọi thêm `/health`, ghi `status` (thường `ok`).
- Manifest cũ được đánh dấu `ok (inferred: /v1/models responded)` — suy ra từ việc endpoint trả model, không bịa thêm.

### 3.4 `prompt_hash` chưa rõ thuật toán

- Giá trị `c9df9fa1` là `PROMPT_VERSION`, thực chất là `sha1(SYSTEM_PROMPT)[:8]`.
- Sửa: thêm `prompt_hash_algorithm` mô tả rõ; không đổi giá trị.

### 3.5 `model.parameter_count` vẫn null

- Không có `gguf` Python reader trong môi trường; `/props` không trả số tham số.
- Không tự bịa. TASK 07.1 audit đã xác minh `4,022,468,096` với cùng model SHA256; giá trị này không được tự động đưa vào manifest TASK 07.2.
- Đây là gap đã biết, không ảnh hưởng identity vì đã có SHA256 + size.

### 3.6 `code.file_hashes` không có ở manifest repair

- 3 run greedy được tạo trước khi thêm `file_hashes`; tại thời điểm repair, `local_llm.py`/`evaluate_rag.py` đã đổi nên không thể tái tạo hash lịch sử.
- Không ghi hash hiện tại vào manifest cũ vì sẽ sai. Run CPU dùng code mới (nếu có) sẽ có 7 hash.
- Đây là lý do cần git sạch/patch hash trong tương lai.

### 3.7 Git dirty

- Commit `ed34bac...`, branch `master`, **153 file thay đổi**.
- Manifest ghi danh sách file (tối đa 200), nhưng không có patch hash. Commit hash một mình không tái tạo được code.
- Khuyến nghị TASK 07.3: commit hoặc lưu `git diff` hash.

### 3.8 Crash survival

- Start manifest được ghi trước khi khởi tạo `RAGPipeline` và trước khi chấm câu đầu tiên.
- Đã quan sát trực tiếp ở CPU repeat01: `manifest.json` tồn tại với `status=running` khi `predictions.csv` mới có một phần câu.
- Thêm `atexit` + `mark_interrupted()`: nếu process thoát bất thường, status chuyển `running → interrupted`, end time/duration được cập nhật.
- Test `test_mark_interrupted_marks_running_once` xác nhận: chỉ đổi run `running`, không đè `completed`.
- Giới hạn: `kill -9`/mất điện không chạy `atexit`; khi đó manifest vẫn còn nhưng status `running` — người đọc phải coi là chưa hoàn tất.

### 3.9 Ghi atomic

- `write_manifest()` ghi file `.json.tmp` rồi `replace()`; tránh JSON nửa vời.
- `write_manifest` được test qua start/finalize và crash marker.

### 3.10 Worker > 1

- `last_request_sampling()` là snapshot toàn cục của request gần nhất.
- Với `--workers 1` (toàn bộ run TASK 07.2) không có race.
- Với `workers > 1`, snapshot có thể bị ghi đè giữa các request; manifest sẽ không đại diện cho từng câu. Đây là giới hạn chưa xử lý.

### 3.11 Device/GPU layers không được ghi

- Manifest có endpoint và `/props` nhưng không có `n_gpu_layers`/device.
- CPU run dùng server riêng port 8382, `--n-gpu-layers 0`; thông tin này nằm ở audit/log, không nằm trong manifest.
- Vì vậy **không thể phân biệt CPU vs GPU chỉ từ manifest** nếu không có tài liệu kèm theo. Đây là gap quan trọng cho TASK 07.3.

## 4. Bằng chứng kiểm tra (GPU greedy)

| Kiểm tra | repeat01 | repeat02 | repeat03 |
|---|---|---|---|
| `status` | completed | completed | completed |
| `duration_seconds` khớp end−start | 385.976 s (khớp) | 450.792 s (khớp) | 346.899 s (khớp) |
| Dataset SHA256 khớp file | có | có | có |
| Số question ID = số dòng predictions | 20 = 20 | 20 = 20 | 20 = 20 |
| Tập ID khớp predictions | có | có | có |
| Model SHA256 khớp | có | có | có |
| Request sampling có seed/temp | 42 / 0.0 | 42 / 0.0 | 42 / 0.0 |
| `resolved_effective_sampling` | có | có | có |
| `inherited_from_server_defaults` | 3 trường | 3 trường | 3 trường |
| `runtime.server_health` | ok (inferred) | ok (inferred) | ok (inferred) |
| `code.file_hashes` | 0 (legacy) | 0 (legacy) | 0 (legacy) |
| `model.parameter_count` | null | null | null |
| Git dirty / changed | true / 153 | true / 153 | true / 153 |

## 5. Trạng thái manifest TASK 07.2

- Schema: `manifest_schema_version = "task072/1"`.
- Tất cả run hoàn tất có `start_time_utc`, `end_time_utc`, `duration_seconds`, `status`, `result`.
- Sampling có 3 lớp rõ ràng:
  1. `client_effective_sampling` (client sẽ gửi gì),
  2. `request_sampling_parameters` (payload thực tế),
  3. `server_default_sampling` + `resolved_effective_sampling` (giá trị cuối cùng, kèm danh sách kế thừa).
- `repair` metadata ghi rõ lý do, nguồn đối chiếu, giá trị gốc, fields changed, và checks.

## 6. Manifest CPU

- CPU repeat01 được tạo bởi code trước khi sửa manifest; đã được repair theo cùng quy trình.
- CPU repeat02/03 (nếu hoàn tất) được tạo bởi code mới, có `client_effective_sampling` đúng, `file_hashes`, `server_health`.
- Kết quả repair/kiểm tra thực tế: xem `_determinism_summary.json` mục `repair` và bảng dưới (cập nhật sau khi CPU hoàn tất).

| Run | Status | Repaired? | Client temp | File hashes | Health |
|---|---|---|---|---:|---|
| `task072_cpu_repeat01_20261208` | (đang cập nhật) | (đang cập nhật) | 0.0 | 0 | inferred |
| `task072_cpu_repeat02_20261208` | (đang cập nhật) | (đang cập nhật) | 0.0 | 7 | ok |
| `task072_cpu_repeat03_20261208` | (đang cập nhật) | (đang cập nhật) | 0.0 | 7 | ok |

## 7. Kết luận

- Manifest TASK 07.2 đủ để trả lời: **run nào, dataset nào, model nào, sampling nào, runtime nào, phần cứng nào, code nào (best-effort), bắt đầu/kết thúc khi nào, kết quả ra sao**.
- Đã loại bỏ lỗi quan trọng nhất: nhầm `config.TEMPERATURE` với sampling thực tế, và che giấu việc phụ thuộc default server.
- Các gap còn lại: `parameter_count`, device/ngl, patch hash khi git dirty, `workers > 1`, và crash do kill cứng.
- Với các gap này, manifest **không được coi là chứng minh tuyệt đối** về tái lập bit-identical; nó là bản ghi trung thực, có thể audit, không bịa giá trị.
