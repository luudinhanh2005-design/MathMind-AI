<#
  setup.ps1 - Bootstrap MathMind-AI trên Windows (mục tiêu: máy mới chạy 1 file).

  Profile mặc định: local (Profile A) - local-first với llama.cpp + GGUF.

  Ví dụ:
    .\setup.ps1                         # setup đầy đủ (Profile A) rồi chạy project
    .\setup.ps1 -NoRun                  # chỉ setup, không chạy
    .\setup.ps1 -SkipFrontend           # bỏ frontend
    .\setup.ps1 -SkipLocalModel         # bỏ cài GGUF/llama-server
    .\setup.ps1 -WithOllama             # cài thêm model Ollama (tuỳ chọn)
    .\setup.ps1 -Profile cloud          # profile cloud (cần API key)
    .\setup.ps1 -InstallPrereqs         # thử cài Python/Node bằng winget (nếu có)

  Yêu cầu tối thiểu:
    - Windows 10/11 + PowerShell
    - Internet (lần đầu)
    - Python 3.10-3.12, Node.js >= 18 (frontend)
#>
[CmdletBinding()]
param(
    [ValidateSet("local", "cloud")]
    [string]$Profile = "local",
    [switch]$NoRun,
    [switch]$SkipFrontend,
    [switch]$SkipModels,
    [switch]$SkipCheck,
    [switch]$WithOllama,
    [switch]$SkipLocalModel,
    [switch]$InstallPrereqs
)

$ErrorActionPreference = "Stop"
$ProjectRoot = Split-Path -Parent $MyInvocation.MyCommand.Path
Set-Location $ProjectRoot

$MIN_PY_MINOR = 10
$MAX_PY_MINOR = 12
$MIN_NODE_MAJOR = 18

# Hiển thị UTF-8 tốt hơn trên Windows PowerShell 5.1
try {
    chcp 65001 > $null
    [Console]::OutputEncoding = New-Object System.Text.UTF8Encoding($false)
    $OutputEncoding = New-Object System.Text.UTF8Encoding($false)
} catch { }

function Write-Step([string]$Text) { Write-Host "==> $Text" -ForegroundColor Cyan }
function Write-Ok([string]$Text)   { Write-Host "    OK  $Text" -ForegroundColor Green }
function Write-Warn([string]$Text) { Write-Host "    !   $Text" -ForegroundColor Yellow }
function Write-Err([string]$Text)  { Write-Host "    X   $Text" -ForegroundColor Red }
function Write-Info([string]$Text) { Write-Host "    -   $Text" -ForegroundColor DarkGray }

function Test-CommandExists([string]$Name) {
    return [bool](Get-Command $Name -ErrorAction SilentlyContinue)
}

function Get-DotEnvValue([string]$Path, [string]$Key) {
    if (-not (Test-Path $Path)) { return "" }
    $line = Select-String -Path $Path -Pattern ("^" + [regex]::Escape($Key) + "=(.*)$") | Select-Object -First 1
    if (-not $line) { return "" }
    return $line.Matches[0].Groups[1].Value.Trim()
}

function Set-DotEnvValue([string]$Path, [string]$Key, [string]$Value) {
    if (-not (Test-Path $Path)) { New-Item -ItemType File -Path $Path -Force | Out-Null }
    $content = Get-Content -Path $Path -Raw -ErrorAction SilentlyContinue
    if ($null -eq $content) { $content = "" }
    $pattern = "(?m)^" + [regex]::Escape($Key) + "=.*$"
    $line = "$Key=$Value"
    $regex = [regex]::new($pattern)
    if ($regex.IsMatch($content)) {
        $new = $regex.Replace($content, $line, 1)
    } else {
        if ($content.Length -gt 0 -and -not $content.EndsWith("`n")) { $content += "`r`n" }
        $new = $content + $line + "`r`n"
    }
    Set-Content -Path $Path -Value $new -Encoding UTF8
}

function Ensure-DotEnvDefault([string]$Path, [string]$Key, [string]$Value) {
    $existing = Get-DotEnvValue -Path $Path -Key $Key
    if (-not $existing) {
        Set-DotEnvValue -Path $Path -Key $Key -Value $Value
        return $true
    }
    return $false
}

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
        if (-not (Test-CommandExists $candidate.Exe)) { continue }
        try {
            $cmdArgs = @()
            $cmdArgs += $candidate.Args
            $cmdArgs += @("-c", "import sys; print('%d.%d' % sys.version_info[:2])")
            $previous = $ErrorActionPreference
            $ErrorActionPreference = "Continue"
            $out = & $candidate.Exe @cmdArgs 2>$null
            $code = $LASTEXITCODE
            $ErrorActionPreference = $previous
            if ($code -eq 0 -and $out) {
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

function Invoke-Checked([string]$Exe, [object[]]$Args, [string]$FailMessage) {
    & $Exe @Args
    if ($LASTEXITCODE -ne 0) { throw $FailMessage }
}

function Try-InstallPrereqs() {
    if (-not $InstallPrereqs) { return }
    if (-not (Test-CommandExists "winget")) {
        Write-Warn "Không tìm thấy winget để tự cài prereqs. Cài thủ công Python/Node."
        return
    }
    if (-not (Resolve-Python)) {
        Write-Step "Cài Python 3.12 bằng winget"
        try { winget install -e --id Python.Python.3.12 --accept-package-agreements --accept-source-agreements } catch { Write-Warn "Cài Python bằng winget thất bại: $($_.Exception.Message)" }
    }
    if (-not $SkipFrontend -and -not (Test-CommandExists "node")) {
        Write-Step "Cài Node.js LTS bằng winget"
        try { winget install -e --id OpenJS.NodeJS.LTS --accept-package-agreements --accept-source-agreements } catch { Write-Warn "Cài Node.js bằng winget thất bại: $($_.Exception.Message)" }
    }
}

function Test-Ollama {
    try {
        $null = Invoke-RestMethod -Uri "http://127.0.0.1:11434/api/tags" -TimeoutSec 3
        return $true
    } catch { return $false }
}

function Resolve-Ollama {
    $cmd = Get-Command ollama -ErrorAction SilentlyContinue
    if ($cmd) { return $cmd.Source }
    $fallback = Join-Path $env:LOCALAPPDATA "Programs\Ollama\ollama.exe"
    if (Test-Path $fallback) { return $fallback }
    return $null
}

function Resolve-LocalLlamaServer([string]$Configured) {
    if ($Configured) {
        $candidate = $Configured
        if (-not [System.IO.Path]::IsPathRooted($candidate)) { $candidate = Join-Path $ProjectRoot $candidate }
        if (Test-Path $candidate) { return (Resolve-Path $candidate).Path }
    }
    $candidates = @(
        (Join-Path $ProjectRoot "tools\llama\llama-server.exe"),
        (Join-Path $ProjectRoot "tools\gguf\bin\llama\llama-server.exe"),
        (Join-Path $ProjectRoot "llama-server.exe")
    )
    foreach ($c in $candidates) { if (Test-Path $c) { return (Resolve-Path $c).Path } }
    $cmd = Get-Command llama-server.exe -ErrorAction SilentlyContinue
    if ($cmd) { return $cmd.Source }
    return ""
}

function Resolve-LocalModel([string]$Configured) {
    if ($Configured) {
        $candidate = $Configured
        if (-not [System.IO.Path]::IsPathRooted($candidate)) { $candidate = Join-Path $ProjectRoot $candidate }
        if (Test-Path $candidate) { return (Resolve-Path $candidate).Path }
    }
    $preferred = @(
        "models\Qwen3-4B-math-v5-merged-Q4_K_M.gguf",
        "models\Qwen3-4B-math-merged-Q4_K_M.gguf",
        "models\qwen3-4b-gguf\Qwen3-4B-math-merged-Q4_K_M.gguf",
        "models\qwen3-4b-gguf\Qwen3-4B-Q4_K_M.gguf"
    )
    foreach ($p in $preferred) {
        $full = Join-Path $ProjectRoot $p
        if (Test-Path $full) { return (Resolve-Path $full).Path }
    }
    $any = Get-ChildItem -Path (Join-Path $ProjectRoot "models") -Filter *.gguf -Recurse -ErrorAction SilentlyContinue | Select-Object -First 1
    if ($any) { return $any.FullName }
    return ""
}

Write-Host ""
Write-Host "=== MathMind AI - Setup (Profile: $Profile) ===" -ForegroundColor Magenta
Write-Host "Project: $ProjectRoot" -ForegroundColor DarkGray
Write-Host ""

Try-InstallPrereqs

# ---------------------------------------------------------------- [1/8] Python
Write-Step "[1/8] Kiểm tra Python ($MIN_PY_MINOR-$MAX_PY_MINOR)"
$python = Resolve-Python
if (-not $python) {
    Write-Err "Không tìm thấy Python. Cài Python 3.10-3.12 rồi chạy lại."
    Write-Info "Winget: winget install -e --id Python.Python.3.12"
    Write-Info "Hoặc tải: https://www.python.org/downloads/windows/"
    exit 1
}
if (-not (Test-PythonSupported $python.Version)) {
    Write-Err "Python $($python.Version) không tương thích (cần 3.$MIN_PY_MINOR-3.$MAX_PY_MINOR)."
    Write-Info "Cài thêm Python 3.12 rồi chạy lại: winget install -e --id Python.Python.3.12"
    exit 1
}
Write-Ok "Python $($python.Version)"

# ------------------------------------------------------------------- [2/8] venv
$venvPython = Join-Path $ProjectRoot ".venv\Scripts\python.exe"
if (-not (Test-Path $venvPython)) {
    Write-Step "[2/8] Tạo môi trường ảo .venv"
    $venvArgs = @()
    $venvArgs += $python.Args
    $venvArgs += @("-m", "venv", ".venv")
    & $python.Exe @venvArgs
    if ($LASTEXITCODE -ne 0 -or -not (Test-Path $venvPython)) { throw "Tạo .venv thất bại." }
    Write-Ok ".venv đã tạo"
} else {
    Write-Step "[2/8] .venv đã tồn tại"
    Write-Ok ".venv"
}

# ------------------------------------------------------------- [3/8] Python deps
Write-Step "[3/8] Cài Python dependencies (torch CPU + requirements.txt)"
Write-Info "Lần đầu có thể mất vài phút (cần Internet)."
Invoke-Checked $venvPython @("-m", "pip", "install", "--upgrade", "pip", "--quiet", "--disable-pip-version-check") "Nâng cấp pip thất bại."
Invoke-Checked $venvPython @("-m", "pip", "install", "torch", "--index-url", "https://download.pytorch.org/whl/cpu", "--quiet", "--disable-pip-version-check") "Cài torch thất bại."
Invoke-Checked $venvPython @("-m", "pip", "install", "-r", "requirements.txt", "--quiet", "--disable-pip-version-check") "Cài requirements.txt thất bại."
Write-Ok "Backend dependencies"

# ---------------------------------------------------------------- [4/8] Frontend
if ($SkipFrontend) {
    Write-Step "[4/8] Bỏ qua frontend (-SkipFrontend)"
} else {
    Write-Step "[4/8] Cài frontend dependencies (npm)"
    $nodeCmd = Get-Command node -ErrorAction SilentlyContinue
    $npmCmd = Get-Command npm -ErrorAction SilentlyContinue
    if (-not $nodeCmd -or -not $npmCmd) {
        if ($Profile -eq "local") {
            Write-Warn "Chưa có Node.js/npm. Frontend sẽ chưa chạy được."
            Write-Info "Cài Node LTS: winget install -e --id OpenJS.NodeJS.LTS"
            Write-Info "Hoặc bỏ qua frontend: .\setup.ps1 -SkipFrontend"
        } else {
            Write-Warn "Chưa có Node.js/npm -> bỏ qua frontend."
        }
    } else {
        $nodeVersion = (& node -v).Trim().TrimStart("v")
        $nodeMajor = 0
        if ($nodeVersion) { $nodeMajor = [int]($nodeVersion.Split(".")[0]) }
        if ($nodeMajor -lt $MIN_NODE_MAJOR) {
            Write-Warn "Node $nodeVersion < $MIN_NODE_MAJOR. Hãy nâng cấp Node.js LTS."
        } elseif (Test-Path (Join-Path $ProjectRoot "frontend\node_modules")) {
            Write-Ok "frontend/node_modules đã có (Node $nodeVersion)"
        } else {
            Push-Location (Join-Path $ProjectRoot "frontend")
            try {
                cmd /c "npm install --no-audit --no-fund"
                if ($LASTEXITCODE -ne 0) {
                    throw "npm install thất bại. Chạy thủ công: cd frontend; npm install"
                }
                Write-Ok "Frontend dependencies (Node $nodeVersion)"
            } finally { Pop-Location }
        }
    }
}

# -------------------------------------------------------- [5/8] .env + profile
Write-Step "[5/8] Cấu hình .env (Profile $Profile)"
if (-not (Test-Path ".env")) {
    Copy-Item ".env.example" ".env"
    Write-Ok "Đã tạo .env từ .env.example"
} else {
    Write-Ok ".env đã tồn tại"
}

# Defaults for Profile A (local)
if ($Profile -eq "local") {
    Ensure-DotEnvDefault ".env" "AI_MODE" "local_first" | Out-Null
    Ensure-DotEnvDefault ".env" "LOCAL_BACKEND" "gguf" | Out-Null
    Ensure-DotEnvDefault ".env" "LOCAL_SERVER_URL" "http://127.0.0.1:8381" | Out-Null
    Ensure-DotEnvDefault ".env" "LOCAL_SERVER_PORT" "8381" | Out-Null
    Ensure-DotEnvDefault ".env" "LOCAL_AUTO_START" "1" | Out-Null
    Ensure-DotEnvDefault ".env" "V2_ORCHESTRATOR_ENABLED" "1" | Out-Null
    Ensure-DotEnvDefault ".env" "LANGGRAPH_ENABLED" "1" | Out-Null
}

$keyNames = @("GROQ_API_KEY", "GEMINI_API_KEY", "OPENROUTER_API_KEY", "MISTRAL_API_KEY", "DASHSCOPE_API_KEY", "CLOUDFLARE_API_TOKEN")
$filledKeys = @()
foreach ($name in $keyNames) {
    $val = Get-DotEnvValue ".env" $name
    if ($val) { $filledKeys += $name }
}
if ($filledKeys.Count -gt 0) {
    Write-Ok "Provider có key: $($filledKeys -join ', ')"
} else {
    if ($Profile -eq "cloud") {
        Write-Warn "Profile cloud nhưng chưa có API key. Hãy thêm key vào .env."
    } else {
        Write-Info "Chưa có API key cloud (ok cho Profile local nếu local model chạy được)."
    }
}

# -------------------------------------------------------- [6/8] Local model (Profile A)
$localModelPath = Resolve-LocalModel (Get-DotEnvValue ".env" "LOCAL_GGUF_MODEL")
$localServerExe = Resolve-LocalLlamaServer (Get-DotEnvValue ".env" "LOCAL_SERVER_EXE")

if ($Profile -eq "local" -and -not $SkipLocalModel) {
    Write-Step "[6/8] Kiểm tra local model GGUF + llama-server (Profile A)"
    if ($localModelPath -and $localServerExe) {
        Write-Ok "Đã có local model: $localModelPath"
        Write-Ok "Đã có llama-server: $localServerExe"
    } else {
        Write-Warn "Thiếu local model hoặc llama-server."
        $setupLocal = Join-Path $ProjectRoot "setup_local_model.ps1"
        if (-not (Test-Path $setupLocal)) {
            throw "Thiếu setup_local_model.ps1 để tự cài local model."
        }
        Write-Info "Sẽ chạy setup_local_model.ps1 -Backend gguf (cần Internet, dung lượng lớn)."
        & powershell -ExecutionPolicy Bypass -File $setupLocal -Backend gguf
        if ($LASTEXITCODE -ne 0) {
            throw "setup_local_model.ps1 thất bại. Xem lỗi phía trên."
        }
        $localModelPath = Resolve-LocalModel (Get-DotEnvValue ".env" "LOCAL_GGUF_MODEL")
        $localServerExe = Resolve-LocalLlamaServer (Get-DotEnvValue ".env" "LOCAL_SERVER_EXE")
    }

    if (-not $localModelPath -or -not $localServerExe) {
        throw "Sau setup local model vẫn thiếu GGUF hoặc llama-server.exe."
    }

    # Ghi lại đường dẫn vào .env để máy mới chạy ổn định
    Set-DotEnvValue ".env" "LOCAL_GGUF_MODEL" $localModelPath
    Set-DotEnvValue ".env" "LOCAL_MODEL_PATH" $localModelPath
    Set-DotEnvValue ".env" "LOCAL_SERVER_EXE" $localServerExe
    Set-DotEnvValue ".env" "LOCAL_LLAMA_SERVER_EXE" $localServerExe
    Ensure-DotEnvDefault ".env" "LOCAL_SERVER_PORT" "8381" | Out-Null
    Ensure-DotEnvDefault ".env" "LOCAL_SERVER_URL" "http://127.0.0.1:8381" | Out-Null
    Write-Ok "Đã cập nhật .env cho local model"
} else {
    Write-Step "[6/8] Bỏ qua local model (Profile $Profile hoặc -SkipLocalModel)"
}

# -------------------------------------------------------- [7/8] Embedding/vector checks
Write-Step "[7/8] Kiểm tra vector DB + model embedding"
$indexOk = (Test-Path "data\vector_db\math.index") -and (Test-Path "data\vector_db\documents.json") -and (Test-Path "data\vector_db\config.json")
if (-not $indexOk) {
    Write-Warn "Thiếu vector DB (data/vector_db). Retrieval sẽ lỗi."
    Write-Info "Cần có math.index, documents.json, config.json trong data/vector_db."
} else {
    Write-Ok "Vector DB đã có sẵn"
}

if ($SkipModels) {
    Write-Warn "Bỏ qua tải model embedding (-SkipModels)"
} else {
    Write-Info "Tải/nạp model embedding (lần đầu có thể ~470 MB)..."
    & $venvPython -c "from sentence_transformers import SentenceTransformer; from config import EMBEDDING_MODEL; SentenceTransformer(EMBEDDING_MODEL)" 2>$null | Out-Null
    if ($LASTEXITCODE -eq 0) {
        Write-Ok "Model embedding sẵn sàng"
    } else {
        Write-Warn "Không tải được model embedding (cần Internet lần đầu)."
    }
}

# -------------------------------------------------------- [8/8] Ollama/check/run
if ($WithOllama) {
    Write-Step "[8/8] Cài model Ollama (tuỳ chọn)"
    $ollamaExe = Resolve-Ollama
    if (-not $ollamaExe) {
        Write-Warn "Chưa cài Ollama. Bỏ qua (https://ollama.com/download)"
    } else {
        foreach ($model in @("qwen2.5:1.5b", "gemma3:4b")) {
            Write-Info "ollama pull $model"
            & $ollamaExe pull $model
            if ($LASTEXITCODE -ne 0) { Write-Warn "pull $model thất bại (bỏ qua)" } else { Write-Ok $model }
        }
    }
} else {
    Write-Step "[8/8] Kiểm tra cuối / chạy project"
}

$checkOk = $true
if ($SkipCheck) {
    Write-Warn "Bỏ qua check_setup.py (-SkipCheck)"
} else {
    Write-Info "Chạy check_setup.py ..."
    & $venvPython "check_setup.py"
    if ($LASTEXITCODE -ne 0) { $checkOk = $false }
}

Write-Host ""
if ($checkOk) {
    Write-Host "=== SETUP HOÀN TẤT ===" -ForegroundColor Green
} else {
    Write-Host "=== SETUP XONG NHƯNG CHECK CHƯA PASS ===" -ForegroundColor Yellow
    Write-Host "Xem lỗi check_setup ở trên. Sửa xong có thể chạy lại: .\setup.ps1 -NoRun" -ForegroundColor Yellow
}

Write-Host ""
Write-Host "Chạy project:" -ForegroundColor White
Write-Host "  .\start_all.ps1                 # llama-server + backend + frontend" -ForegroundColor Gray
Write-Host "  .\start_all.ps1 -SkipFrontend   # chỉ backend (+ llama-server)" -ForegroundColor Gray
Write-Host "  .\setup.ps1 -NoRun              # chỉ setup" -ForegroundColor Gray
Write-Host ""

if (-not $NoRun) {
    if (-not $checkOk) {
        Write-Warn "Bỏ qua tự chạy vì check_setup chưa pass. Dùng -NoRun hoặc sửa lỗi rồi chạy .\start_all.ps1"
        exit 1
    }
    Write-Step "Khởi động project (Profile $Profile)"
    $startArgs = @("-ExecutionPolicy", "Bypass", "-File", (Join-Path $ProjectRoot "start_all.ps1"))
    if ($SkipFrontend) { $startArgs += "-SkipFrontend" }
    if ($Profile -eq "cloud") { $startArgs += "-SkipLlama" }
    & powershell @startArgs
    exit $LASTEXITCODE
}

if ($checkOk) { exit 0 } else { exit 1 }