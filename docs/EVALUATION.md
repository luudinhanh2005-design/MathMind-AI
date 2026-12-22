# Đánh giá

Tài liệu gom toàn bộ cách đo và kết quả đã ghi nhận của MathMind-AI. Số liệu được ghi kèm
ngày đo; các bộ eval cũ vẫn giữ nguyên trong `data/evaluation/`.

## 1. Chạy đánh giá

```powershell
# Retrieval (không cần API key)
.\.venv\Scripts\python.exe evaluate_retrieval.py

# RAG end-to-end (cần API key hoặc Ollama)
.\.venv\Scripts\python.exe evaluate_rag.py --limit 20

# Song song cho provider cloud (Ollama nên để workers=1)
.\.venv\Scripts\python.exe evaluate_rag.py --limit 20 --workers 3

# Chạy tiếp: bỏ qua các câu đã chấm xong trong file predictions cũ
.\.venv\Scripts\python.exe evaluate_rag.py --limit 20 --resume

# So sánh không dùng RAG
.\.venv\Scripts\python.exe evaluate_rag.py --limit 20 --no-rag
```

Kết quả được ghi **sau mỗi câu**, nên có thể `Ctrl+C` giữa chừng mà không mất phần đã chấm.
Báo cáo có thêm cột `difficulty` và mục `by_difficulty` để so sánh nhánh dễ / khó. Kết quả ghi
vào `data/evaluation/rag_report.json` và `data/evaluation/rag_predictions.csv`.

### So sánh 2 lần eval

```powershell
.\.venv\Scripts\python.exe compare_reports.py old_report.json new_report.json
# Ghi ra Markdown để dán vào báo cáo
.\.venv\Scripts\python.exe compare_reports.py old.json new.json --markdown compare.md
```

Script in bảng chênh lệch accuracy / latency / token theo Level và độ khó, kèm phần **cấu hình
thay đổi** giữa hai lần chạy.

### Phân tích câu sai

```powershell
.\.venv\Scripts\python.exe analyze_errors.py data/evaluation/hard_predictions.csv --eval-csv data/evaluation/rag_eval_hard.csv
```

Gom câu sai theo Level / type / trạng thái kiểm chứng, gắn nhãn lý do (bị cắt token, không
trích được đáp án, bài chữ / đơn vị, sai nội dung toán) và in mẫu để đọc.

### Log có cấu trúc

Mỗi lần trả lời ghi một dòng vào `data/logs/runs.jsonl`:

```json
{"ts": "...", "git_commit": "46b1e80", "config_hash": "52c7de98da9f",
 "source": "eval", "provider": "ollama", "model": "qwen2.5:7b",
 "latency": 60.7, "difficulty": "hard", "top_k": 16,
 "verification": "unverified", "total_tokens": 1234, "prompt_version": "7f7916ee"}
```

Tắt bằng `RUN_LOG_ENABLED=0`. Log không bao giờ làm hỏng câu trả lời (lỗi ghi bị bỏ qua).

## 2. Retrieval

Baseline trên 100 câu test (91 câu có nhãn để chấm):

| Chỉ số | Kết quả |
|---|---|
| Coverage@4 (có ít nhất 1 bài) | **100%** |
| Label hit@1 | **95,6%** |
| Label hit@4 | **98,9%** |
| Label MRR | **0,970** |
| Cosine top-1 trung bình | 0,705 |

Retrieval dùng hybrid rerank: cosine của BKAI + boost nhãn + boost khớp từ khoá toán
(`LEXICAL_BOOST=0.15`). Nhờ vậy các câu ngắn như "diện tích hình tròn bán kính 5" trả về đúng
nhóm hình học thay vì bài cùng động từ "tính".

`Answer hit@4` chỉ 5% vì tập test là bài **khác** tập train; trùng đáp án cuối không phải thước
đo tốt cho mức tương đồng đề bài. Dùng `label hit` và đánh giá end-to-end thay thế.

## 3. Kết quả end-to-end (Groq `openai/gpt-oss-120b`)

| Lần chạy | Số câu | Kết quả |
|---|---|---|
| 1 | 20 | 20/20 đúng |
| 2 | 40 | 40/40 đúng |
| 3 | 100 | 98/100 đúng |
| 4 (sau khi sửa lỗi chấm) | 87 | 86/86 câu chấm được đúng, 1 câu hết quota |
| 5 (quota reset, verifier + sửa chấm) | 100 | **99/100 đúng**, 1 câu bị cắt |

Hai lỗi ở lần 3 đã được sửa:

- `\frac83` không được chuẩn hoá thành `8/3`.
- Câu Level 5 bị cắt vì hết 3.000 token; router giờ tự tăng lên 6.000 → 12.000 → 16.000 token.

Lần 4 dừng ở câu 87 vì **hết quota token/ngày** của cả Groq và OpenRouter free tier, không
phải lỗi code.

Lần 5 đã chấm đủ 100 câu. Câu sai duy nhất (Level 5, đếm tam giác Pythagore) bị `truncated`:
model reasoning dùng hết ngân sách token trước khi kịp đưa `\boxed{}`. Đây là giới hạn của model
reasoning trên free tier, không phải lỗi verifier; eval ghi rõ cột `truncated` và in `SAI (CẮT)`.

## 4. Phân loại dễ / khó

`classify_difficulty()` trong `config.py` gọi mô hình nhỏ trong `difficulty_model.py` (đặc
trưng: độ dài, mật độ LaTeX, số biểu thức, nhóm chủ đề). Trọng số ở
`data/models/difficulty.json`, tạo lại bằng `train_difficulty.py`. Bài khó lấy gấp đôi ngữ cảnh
và dùng mức reasoning cao hơn.

Đo trên 4.996 câu MATH held-out (`Level 4-5` = hard):

| Bản | Accuracy | Precision | Recall |
|---|---|---|---|
| Từ khoá cũ | 55,7% | 56,3% | 57,0% |
| Mô hình hiện tại | **66,5%** | **64,5%** | **75,6%** |

Ưu tiên recall: bỏ sót bài khó (đi nhánh dễ) tốn kém hơn việc cấp thêm ngữ cảnh cho một bài
dễ. Kiểm tra lại bất cứ lúc nào:

```powershell
.\.venv\Scripts\python.exe validate_difficulty.py --csv data/processed/math_all_test.csv
```

## 5. Kiểm chứng đáp án bằng SymPy

Sau khi trích `\boxed{}`, pipeline kiểm chứng đáp án bằng SymPy (miễn phí, không gọi API):

| Trạng thái | Ý nghĩa |
|---|---|
| `verified` | Thay nghiệm vào phương trình / hệ đều thỏa mãn |
| `failed` | Chắc chắn không thỏa mãn, kể cả nghiệm ngoại lai (mẫu số bằng 0) |
| `unverified` | Không đủ chắc chắn: bài đếm, chứng minh, đại lượng suy ra, hình học chưa đủ dữ kiện… |

Nguyên tắc thiết kế: **thà `unverified` còn hơn `failed` sai**. Verifier chỉ kết luận `failed`
khi đã trích chắc chắn phương trình, parse được đáp án và phép thế cho kết quả khác 0 rõ ràng.
Vì vậy false negative trên câu đã đúng phải bằng 0.

Verifier cũng không kết luận `failed` chỉ vì đề *có* dấu bất phương trình: dấu đó có thể là
điều kiện phụ (`cho x > 0`) hoặc ràng buộc của bài đếm. Chỉ khi đề thực sự hỏi giải bất phương
trình, hoặc đáp án tự nó là bất phương trình / khoảng nghiệm, nhánh bất phương trình mới chạy.

Khi verifier báo `failed`, pipeline gửi lại lời giải kèm lý do và yêu cầu model sửa đúng **một
lần** (`VERIFY_MAX_RETRIES=1`). Nếu vẫn `failed`, đáp án được giữ lại và CLI in cảnh báo `[✗]`.

Đo offline trên 100 dự đoán của lần chạy đầy đủ (không tốn API):

```powershell
.\.venv\Scripts\python.exe experiments\verify_predictions.py
```

| Chỉ số | Kết quả |
|---|---|
| Verified | 2/100 (2%) |
| Failed | 0/100 |
| Unverified | 98/100 (98%) |
| False negative thô (đúng nhưng bị `failed`) | **0/100 (0%)** |

Tỉ lệ `unverified` cao là dự kiến: phần lớn eval set là bài đếm, bài chữ, hình học và đại lượng
suy ra, không phải dạng "giải phương trình" thuần túy. Báo cáo chi tiết:
`data/evaluation/verifier_report.json`.

`evaluate_rag.py` giữ thêm một guard: nếu đáp án khớp reference nhưng verifier báo `failed`,
trạng thái được hạ xuống `unverified` và **false negative thô vẫn được ghi riêng** trong cột
`verification_raw_status` / `rag_report.json`.

## 6. Kiểm chứng ràng buộc toán học (`math_constraints/`)

`math_constraints/` là lớp kiểm tra deterministic (không gọi LLM, không thêm token, không sửa
đáp án) để chặn các đáp án vi phạm điều kiện toán học chắc chắn. Mặc định `UNKNOWN` (không đủ
dữ kiện); chỉ kết luận `FAIL` khi chắc chắn, mục tiêu false-reject = 0%.

Các nhóm rule chính (chi tiết đầy đủ trong [`MATH_CONSTRAINTS.md`](MATH_CONSTRAINTS.md)):

| Rule | Nhóm | Ý nghĩa |
|---|---|---|
| DOM-01..11 | miền xác định | mẫu ≠ 0, căn ≥ 0, log > 0, tan/cot xác định, độ dài / thể tích > 0, xác suất ∈ [0,1]… |
| EXO-01..03 | nghiệm ngoại lai | thế nghiệm vào phương trình gốc, nghiệm phức, ngoài khoảng |
| ALG-01..05 | đại số | Δ, Vieta, dấu nghiệm, tham số (a = 0) |
| GEO-01..24+ | hình học | bất đẳng thức tam giác, góc, tiếp xúc, Heron… |
| EQV-01/02 | tương đương | hiệu biểu thức rút gọn = 0; numeric spot-check 10 điểm |
| SET-01 | tập nghiệm | khoảng / đoạn / hợp / giao / tập hữu hạn |
| UNIT-01/02 | đơn vị | quy đổi cùng chiều trước khi so; cảnh báo trộn đơn vị (advisory) |
| TRG-01/02 | lượng giác | sin/cos trong [-1,1]; độ–radian mơ hồ → UNKNOWN |
| CMP-01 | đầy đủ nghiệm | phát hiện đáp án **thiếu nghiệm** của phương trình đa thức / hữu tỉ bậc ≤ 4 |
| STEP-01..04, CONS-01 | bước biến đổi | tương đương giữa các bước, nhất quán kết quả |
| SBOX-00 | hạ tầng | vượt budget / timeout trong sandbox → UNKNOWN |

Pipeline (`pipeline evaluate_answer`): Pre-solve → CMP-01 → Roots → Answer → TRG-01/02, dừng
sớm khi chắc chắn `FAIL`. Mọi bước nặng chạy trong worker sandbox (subprocess + timeout 1.5 s +
complexity gate) để biểu thức xấu không treo request.

Benchmark deterministic (không gọi LLM):

```powershell
$env:PYTHONPATH=(Get-Location).Path
$env:PYTHONIOENCODING='utf-8'
.\.venv\Scripts\python.exe scripts\evaluate_constraints.py --min-trap 95 --max-false-reject 0 --show-failures
```

Kết quả đo ngày 20/12/2026 (cùng bộ chạy trong CI):

| Tập | Số ca | Kết quả | Độ trễ |
|---|---|---|---|
| `data/evaluation/constraints/trap_cases.csv` | 176 | bắt **176/176** (100%), precision = recall = F1 = 1,000 | p50 1,38 ms · p95 8,83 ms · max 17,03 ms |
| `data/evaluation/constraints/valid_cases.csv` | 168 | **0** chấm oan (143 PASS, 25 UNKNOWN) | p50 1,21 ms · p95 9,99 ms |

Báo cáo: `reports/math_constraints/benchmark_latest.json`. CI (`.github/workflows/ci.yml`) chặn
build nếu trap < 95% hoặc valid false-reject > 0.

## 7. Kiểm chứng hình học 2D

`geometry_verify.py` tính giá trị kỳ vọng cho một số dạng hình học phẳng có công thức và dữ
kiện số rõ ràng, rồi để `verifier.py` so khớp với đáp án: diện tích / chu vi hình tròn, hình chữ
nhật, hình vuông; diện tích tam giác (đáy–chiều cao hoặc Heron), chu vi; độ dài đoạn thẳng từ
toạ độ, cạnh huyền; góc thứ ba của tam giác; tổng góc trong đa giác.

Quy tắc an toàn: module **chỉ nâng lên `verified` khi chắc chắn**, mọi trường hợp còn lại đều
là `unverified`. Hình học **không bao giờ** trả `failed`. Bài 3D (hình trụ, nón, cầu, thể tích…)
bị loại khỏi phạm vi. Kiểm thử: `tests/test_geometry_verify.py`.

Đo trên 100 reference answer của `rag_eval_geometry.csv`: 3 `verified`, 97 `unverified`,
**0 `failed`**.

## 8. Bộ benchmark chuẩn & đo module tất định

Để tránh mỗi lần đo một bộ khác nhau, repo gom các bộ eval hiện có thành một bộ chuẩn
(`data/evaluation/benchmark/canonical_v1.csv`, 342 ca, có manifest SHA256) và đo mức đóng góp
của từng module tất định (không gọi LLM):

| Module | Xử lý | Dùng / đã xử lý | p50 | p95 |
|---|---|---|---|---|
| `solver_first` | 2/342 | 100% | 0,14 ms | 0,84 ms |
| `math_tools` | 1/342 | 100% | 0,34 ms | 1,11 ms |
| `steps` | 3/342 | 100% | 0,69 ms | 19,65 ms |
| `geometry` | 6/100 | 100% | 1,39 ms | 11,43 ms |

Độ phủ thấp (0,3–6%) là bình thường vì bộ chuẩn chủ yếu là bài chữ (word problem); khi đã nhận
đúng dạng thì các solver tất định dùng đúng 100% kết quả. Đo ngày 20/12/2026:
`scripts/benchmark_modules.py` → `reports/benchmark/modules_latest.md`.

## 9. Kiểm thử tự động

| Hạng mục | Kết quả (20/12/2026) |
|---|---|
| `pytest -q` (toàn bộ `tests/`) | 1.644 test thu thập được, tất cả pass |
| `cd frontend && npx tsc -b` | pass |
| `cd frontend && npx vitest run` | 22 file / 131 test pass |
| `scripts/evaluate_constraints.py --min-trap 95 --max-false-reject 0` | pass |
| `scripts/build_canonical_benchmark.py` + `scripts/benchmark_modules.py` | pass |

Lưu ý: CI hiện chỉ chạy phần Python (constraint benchmark, import, `pytest`, `--show-config`);
`tsc` / `vitest` của frontend chạy thủ công. End-to-end 99/100 là số cũ đo qua Groq, chưa đo
lại trên bộ chuẩn `canonical_v1` với model local.
