# 12 — Sampling vs Runtime Determinism (TASK 07.2)

## 0. Tóm tắt điều hành

- **Temperature = 0 không bảo đảm output giống hệt bit-for-bit trên GPU này.** Trong 3 repeat greedy, 18/20 câu cho output y hệt; 2 câu (`3158`, `3375`) vẫn đổi số giữa các lần chạy dù verdict luôn `FAIL`.
- **Greedy ổn định verdict tốt hơn temp=0.2** (20/20 vs 18/20), nhưng **kém chính xác hơn** (35% vs 51.67%). Nguyên nhân: greedy chọn cùng một đáp án sai một cách hệ thống ở `2996`, `3067`, `3259`, `3397`; temp=0.2 đôi khi “đi lạc” vào đáp án đúng.
- **Bất định còn lại sau khi cố định sampling là do runtime/GPU**, không phải do sampler ngẫu nhiên: seed cố định 42, temperature 0, payload tường minh, nhưng logits gần nhau vẫn có thể đổi do thứ tự/tính toán song song, WDDM, và GPU không exclusive.
- **Kết luận thực dụng:** muốn verdict tái lập cao → greedy; muốn accuracy cao hơn trên model hiện tại → temp=0.2 + nhiều repeat + majority vote, chấp nhận bất định. Không thể vừa greedy vừa kỳ vọng accuracy của sampled.

## 1. Câu hỏi và thiết kế

### 1.1 Câu hỏi

1. Ở `temperature=0` với seed cố định, GPU cho output tất định không?
2. Nếu không, phần bất định đến từ sampling hay từ runtime/GPU?
3. Chuẩn hoá sampling client/server ảnh hưởng thế nào đến khả năng tái lập?
4. CPU có tất định hơn GPU không (cùng model, cùng build, cùng sampling)?
5. Chọn regime nào cho benchmark về sau?

### 1.2 Ba nhóm thí nghiệm

| Nhóm | Thiết bị | Temperature | Seed | top_p | max_tokens | Solver | Số repeat | Nguồn |
|---|---|---:|---:|---:|---:|---|---:|---|
| **B** | GPU | 0.2 | 42 | 0.9 | 3000 (config) / 1536 (thực tế) | OFF | 3 | TASK 07.1, tái sử dụng |
| **A** | GPU | 0.0 | 42 | 0.9 | 1536 | OFF | 3 | TASK 07.2 |
| **C** | CPU | 0.0 | 42 | 0.9 | 1536 | OFF | 3 | TASK 07.2 |

- Cùng dataset 20 câu (`reports/geometry_task06/ab_subset_20.csv`), cùng prompt, cùng evaluator, `--no-rag --no-cache --workers 1`.
- Cùng model `Qwen3-4B-math-v5-merged-Q4_K_M.gguf` (SHA256 `cbae94b4…a9f3`), cùng build `b12606-e412c6f46`.
- B dùng code TASK 07.1; A và C dùng code TASK 07.2 (sampling env tường minh). Evaluator không đổi.

## 2. Chuẩn hoá sampling

### 2.1 Cơ chế

`local_llm.py` đọc các biến `LOCAL_*` và **chỉ gửi field nào được set khác rỗng**:

```
LOCAL_TEMPERATURE, LOCAL_TOP_P, LOCAL_TOP_K, LOCAL_MIN_P,
LOCAL_REPEAT_PENALTY, LOCAL_REPEAT_LAST_N,
LOCAL_PRESENCE_PENALTY, LOCAL_FREQUENCY_PENALTY, LOCAL_SEED
```

Thiết kế này **backward-compatible**: env trống → payload giữ nguyên như trước (temp 0.2, top_p 0.9), không phá hành vi cũ.

### 2.2 Tham số tường minh vs kế thừa default server

Experiment A và C gửi tường minh:

| Tham số | Giá trị gửi |
|---|---:|
| `temperature` | 0.0 |
| `top_p` | 0.9 |
| `top_k` | 20 |
| `min_p` | 0.05 |
| `repeat_penalty` | 1.0 |
| `seed` | 42 |

Không gửi, nên **kế thừa default server**:

| Tham số | Default server |
|---|---:|
| `repeat_last_n` | 64 |
| `presence_penalty` | 0.0 |
| `frequency_penalty` | 0.0 |

Manifest ghi rõ `resolved_effective_sampling` + `inherited_from_server_defaults = ["repeat_last_n","presence_penalty","frequency_penalty"]`, nên không còn phụ thuộc ngầm khó thấy.

### 2.3 Ghi nhận payload thật

`local_llm.last_request_sampling()` lưu snapshot payload gần nhất. Manifest trường `request_sampling_parameters` (ví dụ A):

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
  "enable_thinking": false,
  "payload_keys": ["chat_template_kwargs","max_tokens","messages","min_p","model","repeat_penalty","seed","temperature","top_k","top_p"]
}
```

`payload_keys` chứng minh ba tham số `repeat_last_n`/presence/frequency **không** nằm trong payload — đúng như phân tích kế thừa.

## 3. Kết quả GPU

### 3.1 Accuracy và latency từng run

| Nhóm | Run | Accuracy | PASS | FAIL | UNPARSEABLE | Mean latency | P50 | P95 | Total tokens |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|
| B (temp 0.2) | repeat01 | 55.0% | 11 | 7 | 2 | 13.85 s | 6.88 s | 38.91 s | 19,337 |
| B (temp 0.2) | repeat02 | 50.0% | 10 | 7 | 3 | 14.01 s | 6.56 s | 40.99 s | 18,877 |
| B (temp 0.2) | repeat03 | 50.0% | 10 | 8 | 2 | 15.36 s | 6.49 s | 61.05 s | 19,445 |
| A (greedy) | repeat01 | 35.0% | 7 | 10 | 3 | 19.24 s | 9.57 s | 63.78 s | 18,842 |
| A (greedy) | repeat02 | 35.0% | 7 | 10 | 3 | 22.48 s | 8.35 s | 112.56 s | 18,577 |
| A (greedy) | repeat03 | 35.0% | 7 | 10 | 3 | 17.29 s | 8.63 s | 58.10 s | 18,842 |

- **B:** mean 51.67%, std mẫu 2.89 pp, range 5 pp.
- **A:** mean 35.00%, std mẫu ≈ 0, range 0 pp.

Greedy chậm hơn trung bình (~19.7 s vs 14.4 s/câu) dù ít token hơn, vì một số câu suy luận dài bị “kẹt” ở một hướng duy nhất; P95 của A repeat02 lên 112.56 s.

### 3.2 Ổn định output

| Chỉ số | A (greedy) | B (temp 0.2) |
|---|---:|---:|
| Verdict ổn định | **20/20** | 18/20 |
| Output chính xác ổn định | 18/20 | 18/20 |
| Đáp án chuẩn hoá ổn định | 18/20 | 18/20 |
| Đổi output nhưng verdict giữ nguyên | 2 | 0 |
| Đổi đáp án kéo verdict đổi | 0 | 2 |
| Câu verdict bất định | — | `3053`, `3375` |
| Câu output bất định | `3158`, `3375` | `3053`, `3375` |

Điểm quan trọng: **A đổi output ở `3158`/`3375` nhưng verdict luôn FAIL**, nên “verdict ổn định 20/20” không có nghĩa “output tất định”. Nếu benchmark chỉ nhìn verdict, sẽ che mất bất định runtime.

### 3.3 Câu bất định chi tiết

| ID | A run1 / run2 / run3 | B run1 / run2 / run3 |
|---|---|---|
| `3158` | `825` / `350` / `825` (FAIL ×3) | `25` / `25` / `25` (FAIL ×3) |
| `3375` | `17` / `21` / `17` (FAIL ×3) | `18+2√2` / `27√3/2` (UNPARSEABLE) / `18+2√2` |
| `3053` | `π` ×3 (FAIL) | `2π` (PASS) / `π` (FAIL) / `π` (FAIL) |

`3158` và `3375` cho thấy **cùng một prompt, cùng seed, cùng temperature 0 nhưng số cuối khác nhau** — bằng chứng trực tiếp của nondeterminism runtime/GPU, không phải sampling.

### 3.4 Vì sao greedy kém chính xác hơn

Các câu greedy sai ổn định nhưng temp=0.2 đúng cả 3 lần:

| ID | Reference | Greedy (A) | Temp 0.2 (B) |
|---|---|---|---|
| `2996` | `4√2` | `6+3√3` (FAIL ×3) | `4√2` (PASS ×3) |
| `3067` | `b=0` | `j` (UNPARSEABLE ×3) | `0` (PASS ×3, evaluator chấp nhận dạng gán) |
| `3259` | `106°` | `174°` (FAIL ×3) | `106°` (PASS ×3) |
| `3397` | `√34` | `5√6` (FAIL ×3) | `√34` (PASS ×3) |

Ngược lại, câu greedy đúng còn temp=0.2 sai cả 3 lần:

| ID | Reference | Greedy (A) | Temp 0.2 (B) |
|---|---|---|---|
| `3175` | `40` | `40` (PASS ×3) | `60` (FAIL ×3) |

Đây là **mode collapse**: greedy luôn chọn đỉnh xác suất cao nhất; nếu đỉnh đó sai (do model 4B, prompt, hoặc reasoning ngắn), nó sai một cách kiên định. Sampling mở rộng phân bố, đôi khi rơi vào đáp án đúng — nhưng cũng có thể rơi vào sai. Vì vậy “deterministic” và “correct” là hai trục khác nhau.

### 3.5 Ý nghĩa thống kê (A vs B, majority 2/3)

- B pass-majority only: `2996`, `3067`, `3259`, `3397` → **4 câu**.
- A pass-majority only: `3175` → **1 câu**.
- Discordant = 5, McNemar exact hai phía **p = 0.375**.

Với n=20, khác biệt 51.67% vs 35% **chưa đạt ý nghĩa thống kê**; không thể tuyên bố “temp=0.2 tốt hơn” như một kết luận chắc chắn. Tuy nhiên hướng hiệu ứng nhất quán trên 3 repeat và có cơ chế giải thích (mode collapse) — đủ để **không chọn greedy làm regime benchmark chính** nếu mục tiêu là accuracy.

## 4. Kết quả CPU (Experiment C)

<!-- CPU_RESULTS -->

## 5. Phân rã nguồn bất định

| Nguồn | Kiểm soát được? | Bằng chứng |
|---|---|---|
| Sampling ngẫu nhiên (temp, top_p, top_k, min_p) | Có — đặt tường minh + seed | A/B payload giống hệt qua 3 repeat, `request_sampling_parameters` khớp |
| Server default ngầm | Có — ghi `inherited_from_server_defaults` | 3 tham số kế thừa được liệt kê; không còn ẩn |
| Thứ tự/tính toán song song của GPU | Không (trong môi trường này) | A: 2/20 câu đổi số dù temp=0, seed=42 |
| WDDM / GPU chia sẻ với desktop | Không | VRAM ~5/6 GB đã dùng, không exclusive |
| Continuous batching 4 slot | Không | Server `total_slots=4`; request đơn lẻ vẫn có thể bị ảnh hưởng |
| Nhiệt độ/clock GPU | Không | Không có kiểm soát clock/power |
| Prompt/evaluator | Có — hash trong manifest | `prompt_hash`, `evaluator_hash` |

**Kết luận phân rã:** sau khi cố định sampling, bất định còn lại ở mức **2/20 câu (10%)** trên GPU. Đây là **sàn nhiễu runtime**, không thể loại bỏ bằng cách chỉnh sampler. Muốn thấp hơn phải: chạy CPU (nếu tất định hơn), hoặc chấp nhận sai số và dùng nhiều repeat + báo cáo khoảng tin cậy, hoặc dùng hạ tầng exclusive/deterministic kernel.

## 6. Khuyến nghị

1. **Benchmark chính thức:** dùng `temperature=0.2`, `seed=42`, 3 repeat, báo cáo **mean ± range** và **verdict stability**, không báo một con số duy nhất.
2. **Nếu cần tái lập tuyệt đối để debug:** dùng greedy (A/C) và chấp nhận accuracy thấp hơn; ghi rõ “deterministic regime, not accuracy regime”.
3. **Luôn ghi 3 lớp sampling** trong manifest: client gửi gì, payload thật, giá trị resolve sau default server.
4. **Đặt tường minh cả 9 tham số** ở TASK 07.3 (thêm `repeat_last_n`, `presence_penalty`, `frequency_penalty`) để loại bỏ hoàn toàn phụ thuộc default server.
5. **Không dùng chênh lệch < 5 pp trên 20 câu để kết luận cải tiến**; cần mở rộng mẫu hoặc nhiều repeat hơn.
6. **Ghi device/backend vào manifest** (`gpu`/`cpu`, `n_gpu_layers`) — hiện manifest chưa phân biệt được A và C nếu chỉ đọc file.

## 7. Giới hạn

- n=20 câu, 3 repeat: đủ để phát hiện bất định định tính, **không đủ** để ước lượng chính xác accuracy hay power thống kê.
- CPU chậm hơn ~5–6× nên số repeat bị giới hạn bởi thời gian; nếu một phần không hoàn tất sẽ ghi `PARTIAL`, không suy diễn.
- Không đo được bit-level logits; kết luận “runtime/GPU” dựa trên loại trừ (sampling đã cố định) + quan sát output.
- Không kiểm soát clock GPU, không chạy exclusive, desktop apps chiếm VRAM — đây là môi trường thực, không phải lab lý tưởng.
