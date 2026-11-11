<#
  setup.ps1 - Cài đặt MathMind-AI trên Windows (chạy 1 lần cho mỗi máy).

  Mặc định cài đủ: Python env (torch CPU + requirements) + frontend deps
  + tải trước model embedding + kiểm tra môi trường.

  Ví dụ:
    .\setup.ps1                    # cài đầy đủ
    .\setup.ps1 -WithOllama        # kèm tải model local (qwen2.5:1.5b + gemma3:4b cho OCR)
    .\setup.ps1 -SkipFrontend      # chỉ backend
    .\setup.ps1 -SkipModels        # không tải trước model embedding
    .\setup.ps1 -SkipCheck         # không chạy check_setup.py

  Yêu cầu máy: Python 3.10-3.12, Node.js >= 18 (cho frontend).
#>
[CmdletBinding()]
param(
    [switch]$SkipFrontend,
    [switch]$SkipModels,
    [switch]$SkipCheck,
    [switch]$WithOllama
)

$ErrorActionPreference = "Stop"
Set-Location $PSScriptRoot

$MIN_PY_MINOR = 10
$MAX_PY_MINOR = 12
$MIN_NODE_MAJOR = 18

# Hiển thị tiếng Việt đúng trong Windows PowerShell 5.1
try {
    chcp 65001 > $null
    [Console]::OutputEncoding = New-Object System.Text.UTF8Encoding($false)
    $OutputEncoding = New-Object System.Text.UTF8Encoding($false)
} catch { }

function Write-Step([string]$Text) { Write-Host "==> $Text" -ForegroundColor Cyan }
function Write-Ok([string]$Text)   { Write-Host "    OK  $Text" -ForegroundColor Green }
function Write-Warn([string]$Text) { Write-Host "    !   $Text" -ForegroundColor Yellow }
function Write-Err([string]$Text)  { Write-Host "    X   $Text" -ForegroundColor Red }

# ---------------------------------------------------------------- Python probe
function Resolve-Python {
    $candidates = @(
        @{ Exe = "python"; Args = @() },
        @{ Exe = "py";     Args = @("-3.12") },
        @{ Exe = "py";     Args = @("-3.11") },
        @{ Exe = "py";     Args = @("-3.10") },
        @{ Exe = "py";     Args = @("-3") }
    )
    foreach ($candidate in $candidates) {
        if (-not (Get-Command $candidate.Exe -ErrorAction SilentlyContinue)) { continue }
        try {
            $cmdArgs = @()
            $cmdArgs += $candidate.Args
            $cmdArgs += @("-c", "import sys; print('%d.%d' % sys.version_info[:2])")
            $out = & $candidate.Exe @cmdArgs 2>$null
            if ($LASTEXITCODE -eq 0 -and $out) {
                return [pscustomobject]@{
                    Exe     = $candidate.Exe
                    Args    = $candidate.Args
                    Version = ("$out").Trim()
                }
            }
        } catch { }
    }
    return $null
}

function Test-PythonSupported([string]$Version) {
    $bits = $Version.Split(".")
    if ($bits.Count -lt 2) { return $false }
    if ([int]$bits[0] -ne 3) { return $false }
    $minor = [int]$bits[1]
    return ($minor -ge $MIN_PY_MINOR -and $minor -le $MAX_PY_MINOR)
}

# --------------------------------------------------------------- Ollama probe
function Test-Ollama {
    try {
        $null = Invoke-RestMethod -Uri "http://127.0.0.1:11434/api/tags" -TimeoutSec 3
        return $true
    } catch {
        return $false
    }
}

function Resolve-Ollama {
    $cmd = Get-Command ollama -ErrorAction SilentlyContinue
    if ($cmd) { return $cmd.Source }
    $fallback = Join-Path $env:LOCALAPPDATA "Programs\Ollama\ollama.exe"
    if (Test-Path $fallback) { return $fallback }
    return $null
}

Write-Host ""
Write-Host "=== MathMind AI - Setup ===" -ForegroundColor Magenta
Write-Host ""

# ---------------------------------------------------------------- [1/6] Python
Write-Step "[1/6] Kiểm tra Python (3.$MIN_PY_MINOR - 3.$MAX_PY_MINOR)"
$python = Resolve-Python
if (-not $python) {
    Write-Err "Không tìm thấy Python. Cài Python 3.10-3.12: https://www.python.org/downloads/windows/"
    exit 1
}
if (-not (Test-PythonSupported $python.Version)) {
    Write-Err "Python $($python.Version) không tương thích."
    Write-Host "        faiss-cpu 1.8 + numpy<2 chỉ có wheel cho Python 3.10-3.12." -ForegroundColor DarkGray
    Write-Host "        Cài thêm Python 3.12 (giữ bản hiện tại) rồi chạy lại:" -ForegroundColor DarkGray
    Write-Host "          py -3.12 -m venv .venv" -ForegroundColor DarkGray
    exit 1
}
Write-Ok "Python $($python.Version)"

# ------------------------------------------------------------------- [2/6] venv
$venvPython = Join-Path $PSScriptRoot ".venv\Scripts\python.exe"
if (-not (Test-Path $venvPython)) {
    Write-Step "[2/6] Tạo môi trường ảo .venv"
    $venvArgs = @()
    $venvArgs += $python.Args
    $venvArgs += @("-m", "venv", ".venv")
    & $python.Exe @venvArgs
    if ($LASTEXITCODE -ne 0 -or -not (Test-Path $venvPython)) {
        Write-Err "Tạo .venv thất bại."
        exit 1
    }
    Write-Ok ".venv đã tạo"
} else {
    Write-Step "[2/6] .venv đã tồn tại"
    Write-Ok ".venv"
}

# ------------------------------------------------------------- [3/6] Python deps
Write-Step "[3/6] Cài Python dependencies (torch CPU + requirements.txt)"
Write-Host "    (lần đầu có thể mất 3-10 phút)" -ForegroundColor DarkGray
& $venvPython -m pip install --upgrade pip --quiet --disable-pip-version-check
& $venvPython -m pip install torch --index-url https://download.pytorch.org/whl/cpu --quiet --disable-pip-version-check
if ($LASTEXITCODE -ne 0) {
    Write-Err "Cài torch thất bại (kiểm tra kết nối mạng)."
    exit 1
}
& $venvPython -m pip install -r requirements.txt --quiet --disable-pip-version-check
if ($LASTEXITCODE -ne 0) {
    Write-Err "Cài requirements.txt thất bại. Chạy lại để xem chi tiết:"
    Write-Host "        .\.venv\Scripts\python.exe -m pip install -r requirements.txt" -ForegroundColor DarkGray
    exit 1
}
Write-Ok "Backend dependencies"

# ---------------------------------------------------------------- [4/6] Frontend
if ($SkipFrontend) {
    Write-Step "[4/6] Bỏ qua frontend (-SkipFrontend)"
} else {
    Write-Step "[4/6] Cài frontend dependencies (npm)"
    $nodeCmd = Get-Command node -ErrorAction SilentlyContinue
    $npmCmd = Get-Command npm -ErrorAction SilentlyContinue
    if (-not $nodeCmd -or -not $npmCmd) {
        Write-Warn "Chưa có Node.js/npm -> bỏ qua frontend. Cài Node >= ${MIN_NODE_MAJOR}: https://nodejs.org"
    } else {
        $nodeVersion = (& node -v).Trim().TrimStart("v")
        $nodeMajor = 0
        if ($nodeVersion) { $nodeMajor = [int]($nodeVersion.Split(".")[0]) }
        if ($nodeMajor -lt $MIN_NODE_MAJOR) {
            Write-Warn "Node $nodeVersion < $MIN_NODE_MAJOR -> bỏ qua frontend (cần nâng cấp Node)."
        } elseif (Test-Path (Join-Path $PSScriptRoot "frontend\node_modules")) {
            Write-Ok "frontend/node_modules đã có (Node $nodeVersion)"
        } else {
            Push-Location (Join-Path $PSScriptRoot "frontend")
            try {
                # Dùng cmd để tránh bị ExecutionPolicy chặn npm.ps1
                cmd /c "npm install --no-audit --no-fund"
                if ($LASTEXITCODE -ne 0) {
                    Write-Warn "npm install thất bại. Chạy thủ công: cd frontend; cmd /c `"npm install`""
                } else {
                    Write-Ok "Frontend dependencies (Node $nodeVersion)"
                }
            } finally {
                Pop-Location
            }
        }
    }
}

# -------------------------------------------------------- [5/6] .env + models
Write-Step "[5/6] Cấu hình .env + model embedding"

if (-not (Test-Path ".env")) {
    Copy-Item ".env.example" ".env"
    Write-Warn "Đã tạo .env từ .env.example"
}

$keyNames = @(
    "GROQ_API_KEY", "GEMINI_API_KEY", "OPENROUTER_API_KEY",
    "MISTRAL_API_KEY", "DASHSCOPE_API_KEY", "CLOUDFLARE_API_TOKEN"
)
$filledKeys = @()
foreach ($name in $keyNames) {
    $match = Select-String -Path ".env" -Pattern ("^" + $name + "=(.+)$") -ErrorAction SilentlyContinue |
        Select-Object -First 1
    if ($match -and $match.Matches[0].Groups[1].Value.Trim().Length -gt 0) {
        $filledKeys += $name
    }
}

$ollamaRunning = Test-Ollama
if ($filledKeys.Count -gt 0) {
    Write-Ok "Provider có key: $($filledKeys -join ', ')"
} elseif ($ollamaRunning) {
    Write-Ok "Không có key cloud, nhưng Ollama đang chạy -> dùng model local"
} else {
    Write-Warn "Chưa có API key nào -> hệ thống chỉ chạy retrieval-only."
    Write-Host "        Nhập key (không hiện lên màn hình):" -ForegroundColor DarkGray
    Write-Host "          .\.venv\Scripts\python.exe set_key.py --provider groq" -ForegroundColor DarkGray
}

if ($SkipModels) {
    Write-Warn "Bỏ qua tải model embedding (-SkipModels)"
} else {
    Write-Host "    Tải/nạp model embedding (lần đầu ~470 MB)..." -ForegroundColor DarkGray
    & $venvPython -c "from sentence_transformers import SentenceTransformer; from config import EMBEDDING_MODEL; SentenceTransformer(EMBEDDING_MODEL)" 2>$null | Out-Null
    if ($LASTEXITCODE -eq 0) {
        Write-Ok "Model embedding sẵn sàng"
    } else {
        Write-Warn "Không tải được model embedding (cần internet cho lần đầu)."
        Write-Host "        Backend vẫn chạy nhưng retrieval sẽ lỗi cho tới khi tải được." -ForegroundColor DarkGray
    }
}

# ------------------------------------------- [6/6] Ollama (tuỳ chọn) + kiểm tra
if ($WithOllama) {
    Write-Step "[6/6] Tải model Ollama (qwen2.5:1.5b, gemma3:4b)"
    $ollamaExe = Resolve-Ollama
    if (-not $ollamaExe) {
        Write-Warn "Chưa cài Ollama -> https://ollama.com/download"
    } else {
        foreach ($model in @("qwen2.5:1.5b", "gemma3:4b")) {
            Write-Host "    ollama pull $model ..." -ForegroundColor DarkGray
            & $ollamaExe pull $model
            if ($LASTEXITCODE -ne 0) { Write-Warn "pull $model thất bại (bỏ qua)" }
            else { Write-Ok $model }
        }
    }
} else {
    Write-Step "[6/6] Bỏ qua model Ollama (dùng -WithOllama nếu cần chạy offline/OCR)"
}

$checkOk = $true
if ($SkipCheck) {
    Write-Warn "Bỏ qua check_setup.py (-SkipCheck)"
} else {
    Write-Host "    Chạy check_setup.py ..." -ForegroundColor DarkGray
    & $venvPython "check_setup.py"
    if ($LASTEXITCODE -ne 0) { $checkOk = $false }
}

Write-Host ""
if ($checkOk) {
    Write-Host "=== SẴN SÀNG ===" -ForegroundColor Green
} else {
    Write-Host "=== ĐÃ CÀI XONG, NHƯNG CÒN THIẾU CẤU HÌNH (xem check_setup ở trên) ===" -ForegroundColor Yellow
}
Write-Host ""
Write-Host "Chạy ứng dụng:" -ForegroundColor White
Write-Host "  .\start_all.ps1                 # backend + frontend" -ForegroundColor Gray
Write-Host "  Backend : http://127.0.0.1:8000" -ForegroundColor Gray
Write-Host "  Frontend: http://localhost:5173" -ForegroundColor Gray
Write-Host "  Docs    : http://127.0.0.1:8000/docs" -ForegroundColor Gray
Write-Host ""
Write-Host "Kiểm tra lại bất cứ lúc nào:" -ForegroundColor White
Write-Host "  .\.venv\Scripts\python.exe check_setup.py" -ForegroundColor Gray
Write-Host ""

if ($checkOk) { exit 0 } else { exit 1 }
