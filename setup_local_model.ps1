param(
    [string]$AdapterPath = "",
    [string]$BaseModel = "",
    [switch]$SkipTorch,
    [switch]$SkipTest
)

$ErrorActionPreference = "Stop"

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

# ---------------------------------------------------------------------------
# 3. Cài torch CUDA
# ---------------------------------------------------------------------------
Write-Step "Kiểm tra torch/CUDA"
$cudaReady = $false
try {
    & $Python -c "import torch, sys; sys.exit(0 if torch.cuda.is_available() else 1)" 2>$null
    $cudaReady = ($LASTEXITCODE -eq 0)
} catch {
    $cudaReady = $false
}

if ($cudaReady) {
    $torchInfo = & $Python -c "import torch; print(torch.__version__, torch.cuda.get_device_name(0))"
    Write-Host "OK: $torchInfo" -ForegroundColor Green
} elseif ($SkipTorch) {
    Write-Host "Bỏ qua cài torch theo yêu cầu (-SkipTorch)." -ForegroundColor Yellow
} else {
    Write-Host "Chưa có torch CUDA, đang cài bản cu124 (có thể mất vài phút)..." -ForegroundColor Yellow
    & $Python -m pip install --upgrade torch --index-url https://download.pytorch.org/whl/cu124
    if ($LASTEXITCODE -ne 0) {
        Write-Error "Cài torch CUDA thất bại."
        exit 1
    }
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
$baseDir = Join-Path $ModelsDir (Get-Slug $BaseModel)

if (Test-Path (Join-Path $baseDir "config.json")) {
    Write-Host "Base đã có sẵn: $baseDir" -ForegroundColor Green
} else {
    Write-Step "Tải base model $BaseModel"
    $code = @"
from huggingface_hub import snapshot_download
snapshot_download(repo_id=r"$BaseModel", local_dir=r"$baseDir")
print("downloaded", r"$baseDir")
"@
    & $Python -c $code
    if ($LASTEXITCODE -ne 0) {
        Write-Error "Tải base thất bại. Kiểm tra tên base hoặc mạng."
        exit 1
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
    Write-Step "Chạy thử (lần đầu sẽ nạp model, có thể mất 1-2 phút)"
    & $Python (Join-Path $Root "local_llm.py") --selftest "Tính 2 + 2"
    if ($LASTEXITCODE -ne 0) {
        Write-Error "Chạy thử thất bại."
        exit 1
    }
}

Write-Host ""
Write-Host "Xong. Khởi động lại backend để dùng model local." -ForegroundColor Green
Write-Host "  .\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000" -ForegroundColor Gray
