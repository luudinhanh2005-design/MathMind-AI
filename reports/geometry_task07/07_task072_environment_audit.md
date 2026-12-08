# 07 — Environment Audit (TASK 07.2)

## 0. Phạm vi và thời điểm

- Thời điểm audit: `2026-12-08T07:18Z` (14:18 giờ địa phương, UTC+7).
- Mục đích: ghi lại **môi trường thực tế** dùng cho TASK 07.2 (model, runtime, sampling, phần cứng, Git), không suy đoán từ báo cáo cũ.
- Nguyên tắc: giá trị nào không xác minh được ghi `UNKNOWN`/`null` kèm lý do; không ghi secret.

## 1. Model

| Trường | Giá trị | Cách xác minh |
|---|---|---|
| Đường dẫn | `E:\MathMind-AI\models\qwen3-4b-gguf\Qwen3-4B-math-v5-merged-Q4_K_M.gguf` | `/props.model_path`, `/v1/models` |
| Kích thước file | `2,497,280,576` bytes | `Get-Item` |
| SHA256 | `cbae94b49845e2cb3c38c17862b3626d33812e1a95091816a1bd805ae44ca9f3` | hash file (TASK 07.1, file không đổi) |
| mtime | `2026-12-07 17:48:32` local | `Get-Item` |
| Quantization | `Q4_K - Medium` | `/v1/models` metadata + `/props` |
| n_ctx server | `12288` | `/props.default_generation_settings.n_ctx` |
| n_ctx_train | `40960` | TASK 07.1 audit (cùng file hash) |
| n_params | `4,022,468,096` | TASK 07.1 audit (cùng file hash) |
| Arch / vocab | `qwen3` / `151936` | TASK 07.1 audit (cùng file hash) |

**Lưu ý sai lệch kích thước:** `/v1/models` báo `size = 2,491,323,904` trong khi file thực tế là `2,497,280,576` bytes (chênh ~5.96 MB). Giá trị `size` của server có thể không tính đầy đủ header/metadata GGUF. Danh tính model nên dùng **đường dẫn + SHA256 + file size**, không dùng `size` của `/v1/models`.

## 2. Runtime / server

| Trường | Giá trị |
|---|---|
| Runtime | `llama.cpp` / `llama-server` |
| Binary | `E:\MathMind-AI\tools\gguf\bin\llama\llama-server.exe` |
| Version | `1.0.0-dev (build 12606, commit e412c6f46)` |
| Build compiler | `Clang 22.1.8 for Windows x86_64` |
| `/props.build_info` | `b12606-e412c6f46` |
| Endpoint | `http://127.0.0.1:8381` |
| PID / start | `9324`, `2026-12-08 11:50:37` local |
| Command line | `llama-server.exe --model <gguf> --host 127.0.0.1 --port 8381 --ctx-size 12288 --n-gpu-layers -1` |
| `total_slots` | `4` |
| `n_ctx` top-level trong `/props` | `null` (dùng `default_generation_settings.n_ctx = 12288`) |

Server **không** được truyền flag sampling nào (`--temp`, `--top-k`, `--seed`, ...). Vì vậy mọi tham số không gửi trong request sẽ rơi về default của server.

### Server default sampling (`/props.default_generation_settings.params`)

| Tham số | Giá trị |
|---|---:|
| `seed` | `4294967295` (sentinel random) |
| `temperature` | `0.6000000238418579` |
| `top_k` | `20` |
| `top_p` | `0.949999988079071` |
| `min_p` | `0.05000000074505806` |
| `repeat_penalty` | `1.0` |
| `repeat_last_n` | `64` |
| `presence_penalty` | `0.0` |
| `frequency_penalty` | `0.0` |
| `mirostat` | `0` |
| `samplers` | `penalties → dry → top_n_sigma → top_k → typ_p → top_p → min_p → xtc → temperature` |
| `backend_sampling` | `false` |
| `reasoning_format` | `none` |
| `chat_format` | `Content-only` |

## 3. Client / config

### 3.1 `.env` (chỉ các khóa không phải secret)

| Khóa | Giá trị |
|---|---|
| `LLM_PROVIDER` | `local` |
| `TEMPERATURE` | `0.2` |
| `MAX_OUTPUT_TOKENS` | `3000` |
| `REQUEST_TIMEOUT` | `120` |
| `LOCAL_BACKEND` | `gguf` |
| `LOCAL_GGUF_MODEL` / `LOCAL_MODEL_PATH` | cùng đường dẫn GGUF ở mục 1 |
| `LOCAL_N_GPU_LAYERS` | `-1` |
| `LOCAL_MAX_CONTEXT` | `12288` |
| `LOCAL_MAX_NEW_TOKENS` | `1536` |
| `LOCAL_ENABLE_THINKING` | `0` |
| `LOCAL_SERVER_PORT` / `LOCAL_SERVER_URL` | `8381` / `http://127.0.0.1:8381` |
| `LOCAL_AUTO_START` | `1` |
| `LOCAL_SERVER_STARTUP_S` | `180` |

`local_llm.generate()` mặc định `temperature=0.2`, `top_p=0.9`. `max_tokens` thực tế bị chặn bởi `LOCAL_MAX_NEW_TOKENS=1536`, nên request dùng **1536**, không phải 3000.

### 3.2 Sampling của Experiment A (greedy, TASK 07.2)

Env đặt tường minh khi chạy:

```
LOCAL_TEMPERATURE=0
LOCAL_TOP_P=0.9
LOCAL_TOP_K=20
LOCAL_MIN_P=0.05
LOCAL_REPEAT_PENALTY=1.0
LOCAL_SEED=42
```

Các biến **không** đặt: `LOCAL_REPEAT_LAST_N`, `LOCAL_PRESENCE_PENALTY`, `LOCAL_FREQUENCY_PENALTY`. Vì vậy ba tham số này lấy default server (`64`, `0.0`, `0.0`). Đây là điểm cần siết ở TASK 07.3 nếu muốn “không phụ thuộc default server” tuyệt đối.

Request payload thực tế (từ manifest, `request_sampling_parameters`):

```json
{
  "max_tokens": 1536,
  "temperature": 0.0,
  "top_p": 0.9,
  "top_k": 20,
  "min_p": 0.05,
  "repeat_penalty": 1.0,
  "repeat_last_n": null,
  "presence_penalty": null,
  "frequency_penalty": null,
  "seed": 42,
  "enable_thinking": false
}
```

**Lưu ý:** `config.TEMPERATURE = 0.2` là cấu hình provider, **không phải** giá trị local request trong Experiment A. Manifest phiên bản đầu ghi nhầm `client_effective_sampling.temperature = 0.2`; trường `request_sampling_parameters` mới là nguồn đúng. Việc sửa manifest được ghi ở `13_manifest_reliability_audit.md`.

## 4. Phần cứng / OS

| Thành phần | Giá trị |
|---|---|
| OS | Windows 10 Home `10.0.19045` |
| CPU | Intel Xeon E5-2670 v2 @ 2.50 GHz, 10 core / 20 logical |
| RAM | `33,476,852` KB ≈ **31.93 GiB** (available lúc audit: 9.12 GiB) |
| GPU | NVIDIA GeForce GTX 1660 Ti, **6144 MiB** VRAM |
| Driver | `621.47` (NVIDIA-SMI 621.47, KMD 621.47) |
| CUDA UMD | `13.5` |
| Compute mode | WDDM (desktop), không exclusive |
| VRAM đang dùng | ~`4992 MiB` (gồm desktop apps + llama-server) |
| `nvcc` | không có trong PATH → không xác minh được CUDA toolkit; chỉ có driver/CUDA UMD |
| Python | `3.12.10` (venv `.venv`) |
| pandas / numpy / psutil | `2.2.3` / `1.26.4` / `7.2.2` |

## 5. Git (best-effort)

| Trường | Giá trị |
|---|---|
| Git exe | `C:\Program Files\Git\cmd\git.exe` |
| Repo | `E:\MathMind-AI` |
| Commit | `ed34bacc2840eefd81eddbce3d79277109c7ff4e` |
| Branch | `master` |
| Dirty | **có**, 153 file thay đổi tại thời điểm chạy |
| Safe directory | đã thêm `E:/MathMind-AI` (do khác owner) |

Vì working tree bẩn, commit hash **không đủ** để tái tạo chính xác code đã chạy. Manifest TASK 07.2 ghi thêm danh sách file thay đổi (tối đa 200 dòng) và trạng thái dirty, nhưng chưa có patch hash. Đây là giới hạn đã biết.

## 6. Thí nghiệm CPU (Experiment C)

- Đã xác minh **khả thi**: chạy thêm một `llama-server` thứ hai trên port `8382`, cùng model, `--n-gpu-layers 0`, `--ctx-size 12288`, `--threads 10`, cùng build `b12606-e412c6f46`.
- Probe với prompt ngắn, `max_tokens=16`: ~`2.45–3.58 s` cho 16 completion token → **~4.5–6.5 tok/s** (chỉ là probe, không phải benchmark).
- 3 repeat CPU (`task072_cpu_repeat01/02/03_20261208`) được chạy với cùng sampling env như Experiment A, `--no-rag --no-cache --workers 1`, dataset 20 câu.
- Tại thời điểm audit, CPU repeat01 đang chạy; kết quả đầy đủ (hoặc trạng thái `PARTIAL`/`NOT_RUN` nếu quá chậm) được ghi ở `11_sampling_determinism_comparison.csv` và `12_sampling_determinism_analysis.md`.
- CPU server dùng chung RAM với GPU server; GPU server vẫn hoạt động trên port 8381. Không có exclusive access.

## 7. Drift / rủi ro đã biết

1. **Server default khác client**: temp 0.6, top_p 0.95, min_p 0.05, seed random. Nếu client không gửi tường minh, kết quả phụ thuộc default server. TASK 07.2 đã gửi tường minh temp/top_p/top_k/min_p/repeat_penalty/seed; còn `repeat_last_n`/presence/frequency vẫn dựa vào default server.
2. **`max_tokens` thực tế 1536**, không phải `MAX_OUTPUT_TOKENS=3000` trong `.env`.
3. **Model `size` metadata lệch file size** (~5.96 MB); dùng SHA256 làm identity.
4. **GPU WDDM + desktop apps**: VRAM ~5 GB/6 GB đã dùng, không exclusive; đây là nguồn nondeterminism runtime không kiểm soát được.
5. **Git dirty**: 153 file thay đổi, không có patch hash.
6. **Không có `nvcc`**: không xác minh được CUDA toolkit build; chỉ ghi nhận driver/CUDA UMD.
7. **Server build**: `b12606-e412c6f46` khớp với báo cáo TASK 07.1 (`00_environment_audit.md`, `06_task071_final_report.md`). Không có sai lệch build giữa hai task.
8. **Không thể bảo đảm deterministic tuyệt đối**: continuous batching 4 slot, GPU kernels, WDDM; temperature 0 chỉ loại bỏ sampling ngẫu nhiên, không loại bỏ nondeterminism số học.

## 8. Checklist tái lập

| Hạng mục | Trạng thái |
|---|---|
| Model path + SHA256 + size | có |
| Dataset path + SHA256 + question IDs | có (manifest) |
| Prompt version | có (chuỗi version) |
| Evaluator hash | có (`answer_equivalence.py`) |
| Server build + `/props` snapshot | có |
| Request sampling tường minh | có (trừ 3 tham số ghi ở mục 3.2) |
| Start/end UTC + duration | có (manifest TASK 07.2) |
| Hardware snapshot | có |
| Git commit/branch/dirty/file list | có (best-effort) |
| Full `pip freeze` | **không** |
| Patch hash / diff hash | **không** |
| Exclusive GPU | **không** |
