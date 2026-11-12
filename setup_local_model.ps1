param(
    [string]$AdapterPath = "",
    [string]$BaseModel = "",
    [switch]$SkipTorch,
    [switch]$SkipTest
)

$ErrorActionPreference = "Stop"

# Console/console-redirect dùng UTF-8 để tiếng Việt không bị vỡ khi pip/python in ra.
try { [Console]::OutputEncoding = [System.Text.Encoding]::UTF8 } catch { }
$OutputEncoding = [System.Text.Encoding]::UTF8
$env:PYTHONUTF8 = "1"
$env:PYTHONIOENCODING = "utf-8"

$Root = Split-Path -Parent $MyInvocation.MyCommand.Path
$Python = Join-Path $Root ".venv\Scripts\python.exe"
$ModelsDir = Join-Path $Root "models"

function Write-Step([string]$Message) {
    Write-Host ""
    Write-Host "=== $Message ===" -ForegroundColor Cyan
}

function Get-Slug([string]$Value) {
    $leaf = ($Value.TrimEnd("/") -split "/")[-1]
    return (($leaf.ToLower() -replace "[^a-z0-9]+", "-").Trim("-"))
}

function Test-CudaReady {
    $probe = Invoke-PythonQuiet "import torch, sys; sys.exit(0 if torch.cuda.is_available() else 1)"
    return ($probe.Code -eq 0)
}

function Invoke-PythonQuiet([string]$Code) {
    # Chạy python và gom cả stderr: thiếu torch/bnb là chuyện bình thường,
    # không được để $ErrorActionPreference = "Stop" biến nó thành lỗi chết.
    $previous = $ErrorActionPreference
    $ErrorActionPreference = "Continue"
    try {
        $output = & $Python -c $Code 2>&1
        $code = $LASTEXITCODE
    } finally {
        $ErrorActionPreference = $previous
    }
    return [pscustomobject]@{
        Code   = $code
        Output = (($output | Out-String).Trim())
    }
}

if (-not (Test-Path $Python)) {
    Write-Error "Không thấy Python của project: $Python"
    exit 1
}

New-Item -ItemType Directory -Force $ModelsDir | Out-Null

# ---------------------------------------------------------------------------
# 1. Copy adapter nếu người dùng truyền -AdapterPath
# ---------------------------------------------------------------------------
if ($AdapterPath) {
    $source = Get-Item $AdapterPath
    if (-not $source.PSIsContainer) {
        Write-Error "-AdapterPath phải là thư mục chứa adapter_config.json"
        exit 1
    }
    $target = Join-Path $ModelsDir $source.Name
    if (Test-Path $target) {
        Write-Host "Đã có $target, bỏ qua copy." -ForegroundColor Yellow
    } else {
        Write-Step "Copy adapter vào models/"
        Copy-Item $source.FullName $target -Recurse
    }
}

# ---------------------------------------------------------------------------
# 2. Tìm adapter
# ---------------------------------------------------------------------------
Write-Step "Dò adapter trong models/"
$adapters = Get-ChildItem $ModelsDir -Directory -ErrorAction SilentlyContinue |
    Where-Object { Test-Path (Join-Path $_.FullName "adapter_config.json") }

if (-not $adapters) {
    Write-Host "Chưa có adapter. Hãy copy thư mục qwen3_4b_math_final vào:" -ForegroundColor Red
    Write-Host "  $ModelsDir" -ForegroundColor White
    exit 1
}

$adapter = $adapters | Where-Object { $_.Name -match "final" } | Select-Object -First 1
if (-not $adapter) { $adapter = $adapters | Select-Object -First 1 }
Write-Host "Dùng adapter: $($adapter.Name)" -ForegroundColor Green

$adapterConfig = Get-Content (Join-Path $adapter.FullName "adapter_config.json") -Raw |
    ConvertFrom-Json
$adapterBase = [string]$adapterConfig.base_model_name_or_path

if (-not $BaseModel) { $BaseModel = $adapterBase }
if (-not $BaseModel) {
    Write-Error "adapter_config.json không ghi base_model_name_or_path. Chạy lại với -BaseModel Qwen/Qwen3-4B"
    exit 1
}

Write-Host "Base model : $BaseModel" -ForegroundColor Gray
Write-Host "LoRA       : r=$($adapterConfig.r), alpha=$($adapterConfig.lora_alpha)" -ForegroundColor Gray

# Base có thể là thư mục trên máy (lúc train) hoặc repo id trên HuggingFace.
$baseIsLocalDir = $false
if ($BaseModel -match '^[A-Za-z]:[\\/]' -or $BaseModel.StartsWith("\\")) {
    if (Test-Path (Join-Path $BaseModel "config.json")) {
        $baseIsLocalDir = $true
        Write-Host "Dùng base cục bộ: $BaseModel" -ForegroundColor Green
    } else {
        Write-Host "Đường dẫn base không tồn tại: $BaseModel" -ForegroundColor Yellow
        Write-Host "Chuyển sang tải theo repo id. Ví dụ: -BaseModel Qwen/Qwen3-4B" -ForegroundColor Yellow
        exit 1
    }
}

# ---------------------------------------------------------------------------
# 3. Cài torch bản CUDA
# ---------------------------------------------------------------------------
Write-Step "Kiểm tra torch/CUDA"
$cudaReady = Test-CudaReady

if ($cudaReady) {
    $torchInfo = & $Python -c "import torch; print(torch.__version__, '| CUDA', torch.version.cuda, '|', torch.cuda.get_device_name(0))"
    Write-Host "OK: $torchInfo" -ForegroundColor Green
}
elseif ($SkipTorch) {
    Write-Host "Bỏ qua cài torch theo yêu cầu (-SkipTorch)." -ForegroundColor Yellow
    Write-Host "Model sẽ chạy CPU float32 — rất chậm." -ForegroundColor Yellow
}
else {
    # Lấy đúng version đang cài để đổi +cpu -> +cuXXX mà KHÔNG hạ version.
    # pip install --upgrade sẽ không làm gì khi 2.14.1+cpu > 2.6.0+cu124.
    $torchVer = ""
    $verProbe = Invoke-PythonQuiet "import torch; print(torch.__version__.split('+')[0])"
    if ($verProbe.Code -eq 0 -and $verProbe.Output) {
        $torchVer = $verProbe.Output.Trim()
    } else {
        $verProbe = Invoke-PythonQuiet "import importlib.metadata as m; print(m.version('torch').split('+')[0])"
        if ($verProbe.Code -eq 0 -and $verProbe.Output) {
            $torchVer = $verProbe.Output.Trim()
        }
    }

    if ($torchVer) {
        Write-Host "Đang có torch $torchVer (bản CPU). Sẽ cài $torchVer+cuXXX..." -ForegroundColor Yellow
    } else {
        Write-Host "Chưa cài torch. Sẽ cài bản CUDA mới nhất..." -ForegroundColor Yellow
    }

    $installed = $false
    foreach ($cu in @("cu126", "cu128", "cu129")) {
        $indexUrl = "https://download.pytorch.org/whl/$cu"
        $spec = if ($torchVer) { "torch==$torchVer+$cu" } else { "torch" }
        Write-Host "Thử $spec từ $cu (tải ~2.6GB)..." -ForegroundColor Gray
        & $Python -m pip install --force-reinstall --no-deps $spec --index-url $indexUrl
        if ($LASTEXITCODE -eq 0) {
            $installed = $true
            break
        }
        Write-Host "Không có bản $cu phù hợp, thử tiếp..." -ForegroundColor Yellow
    }

    if (-not $installed) {
        Write-Error @"
Không cài được torch CUDA tự động.
Hãy chạy tay (chọn 1 dòng):
  $Python -m pip install --force-reinstall --no-deps torch --index-url https://download.pytorch.org/whl/cu126
  $Python -m pip install --force-reinstall --no-deps torch --index-url https://download.pytorch.org/whl/cu128
"@
        exit 1
    }

    if (-not (Test-CudaReady)) {
        $diag = (Invoke-PythonQuiet "import torch; print(torch.__version__, '| cuda_build=', torch.version.cuda)").Output
        Write-Error @"
Đã cài torch nhưng GPU vẫn không dùng được ($diag).
Kiểm tra: driver NVIDIA (nvidia-smi) và card có hỗ trợ CUDA không.
"@
        exit 1
    }

    $torchInfo = & $Python -c "import torch; print(torch.__version__, '| CUDA', torch.version.cuda, '|', torch.cuda.get_device_name(0))"
    Write-Host "OK: $torchInfo" -ForegroundColor Green
}

Write-Step "Cài thư viện local"
& $Python -m pip install -r (Join-Path $Root "requirements-local.txt")
if ($LASTEXITCODE -ne 0) {
    Write-Error "Cài requirements-local.txt thất bại."
    exit 1
}

# ---------------------------------------------------------------------------
# 4. Tải base model về models/<slug>
# ---------------------------------------------------------------------------
if ($baseIsLocalDir) {
    $baseDir = $BaseModel
} else {
    $baseDir = Join-Path $ModelsDir (Get-Slug $BaseModel)

    # Chỉ bỏ qua khi base đã đủ TOÀN BỘ shard, không chỉ có config.json.
    # Không redirect stderr: thông báo "thiếu file nào" in ra rất hữu ích.
    & $Python (Join-Path $Root "local_llm.py") --check-base $baseDir
    $baseReady = ($LASTEXITCODE -eq 0)

    if ($baseReady) {
        Write-Host "Base đã đủ file: $baseDir" -ForegroundColor Green
    } else {
        Write-Step "Tải base model $BaseModel (khoảng 8GB, 5-15 phút)"
        Write-Host "Nếu repo riêng tư, đặt trước: `$env:HF_TOKEN='hf_...'" -ForegroundColor Gray
        & $Python (Join-Path $Root "local_llm.py") --download-base $BaseModel $baseDir
        if ($LASTEXITCODE -ne 0) {
            Write-Error "Tải base thất bại. Kiểm tra tên base hoặc mạng (chạy lại sẽ tải tiếp, không mất phần đã tải)."
            exit 1
        }
    }
}

# ---------------------------------------------------------------------------
# 5. Kiểm tra cấu hình và chạy thử
# ---------------------------------------------------------------------------
Write-Step "Trạng thái model local"
& $Python (Join-Path $Root "local_llm.py")
if ($LASTEXITCODE -ne 0) {
    Write-Error "Không dò được model local."
    exit 1
}

if (-not $SkipTest) {
    $localScript = Join-Path $Root "local_llm.py"
    Write-Step "Chạy thử (lần đầu nạp model 4-bit, có thể mất 1-2 phút)"
    & $Python $localScript --selftest "Tính 2 + 2"
    if ($LASTEXITCODE -ne 0) {
        Write-Host ""
        Write-Host "Chạy thử thất bại." -ForegroundColor Red
        Write-Host "Xem lỗi ở trên. Vài nguyên nhân thường gặp:" -ForegroundColor Yellow
        Write-Host "  - Lỗi bitsandbytes/4-bit  -> chạy lại với LOCAL_LOAD_IN_4BIT=0 (CPU, chậm)"
        Write-Host "  - Lỗi hết VRAM (6GB)      -> giảm LOCAL_MAX_NEW_TOKENS=512 trong .env"
        Write-Host "  - Thiếu file base         -> python local_llm.py --download-base"
        Write-Host ""
        Write-Host "Chạy lại thử nghiệm:" -ForegroundColor Gray
        Write-Host "  `$env:LOCAL_LOAD_IN_4BIT='0'; & '$Python' '$localScript' --selftest" -ForegroundColor Gray
        exit 1
    }
}

Write-Host ""
Write-Host "Xong. Khởi động lại backend để dùng model local." -ForegroundColor Green
Write-Host "  .\start_backend.ps1" -ForegroundColor Gray
