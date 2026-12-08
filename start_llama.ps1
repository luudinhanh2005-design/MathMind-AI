param(
    [string]$ModelPath = "",
    [string]$ServerExe = "",
    [string]$BindHost = "127.0.0.1",
    [int]$Port = 8381,
    [int]$ContextSize = 8192,
    [int]$GpuLayers = -1,
    [int]$Threads = 0,
    [int]$StartupTimeoutSec = 180
)

$ErrorActionPreference = "Stop"
$ProjectRoot = Split-Path -Parent $MyInvocation.MyCommand.Path

function Get-DotEnvValue([string]$Path, [string]$Key) {
    if (-not (Test-Path $Path)) { return "" }
    $line = Select-String -Path $Path -Pattern ("^" + [regex]::Escape($Key) + "=(.*)$") | Select-Object -First 1
    if (-not $line) { return "" }
    return $line.Matches[0].Groups[1].Value.Trim()
}

function Resolve-LocalLlamaServer([string]$ProjectRoot, [string]$Configured) {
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

function Resolve-LocalModel([string]$ProjectRoot, [string]$Configured) {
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

function Test-ServerReady([string]$Url) {
    try {
        $r = Invoke-RestMethod -Uri ($Url.TrimEnd('/') + "/health") -TimeoutSec 2 -ErrorAction Stop
        if ($null -ne $r.status) { return "$($r.status)".ToLower() -in @("ok", "healthy") }
        return $true
    } catch {
        try {
            $r2 = Invoke-WebRequest -Uri ($Url.TrimEnd('/') + "/v1/models") -TimeoutSec 2 -UseBasicParsing -ErrorAction Stop
            return $r2.StatusCode -ge 200 -and $r2.StatusCode -lt 300
        } catch { return $false }
    }
}

$envPath = Join-Path $ProjectRoot ".env"
if (-not $ModelPath) { $ModelPath = Get-DotEnvValue $envPath "LOCAL_GGUF_MODEL" }
if (-not $ModelPath) { $ModelPath = Get-DotEnvValue $envPath "LOCAL_MODEL_PATH" }
if (-not $ServerExe) { $ServerExe = Get-DotEnvValue $envPath "LOCAL_SERVER_EXE" }
if (-not $ServerExe) { $ServerExe = Get-DotEnvValue $envPath "LOCAL_LLAMA_SERVER_EXE" }
$envPort = Get-DotEnvValue $envPath "LOCAL_SERVER_PORT"
if ($envPort -and -not $PSBoundParameters.ContainsKey('Port')) { $Port = [int]$envPort }
$envCtx = Get-DotEnvValue $envPath "LOCAL_MAX_CONTEXT"
if ($envCtx -and -not $PSBoundParameters.ContainsKey('ContextSize')) { $ContextSize = [int]$envCtx }
$envGpu = Get-DotEnvValue $envPath "LOCAL_N_GPU_LAYERS"
if ($envGpu -and -not $PSBoundParameters.ContainsKey('GpuLayers')) { $GpuLayers = [int]$envGpu }

$ModelPath = Resolve-LocalModel -ProjectRoot $ProjectRoot -Configured $ModelPath
$ServerExe = Resolve-LocalLlamaServer -ProjectRoot $ProjectRoot -Configured $ServerExe
$baseUrl = "http://${BindHost}:${Port}"

if (Test-ServerReady $baseUrl) {
    Write-Host "llama-server đã sẵn sàng tại $baseUrl" -ForegroundColor Green
    exit 0
}

if (-not $ServerExe) {
    throw "Không tìm thấy llama-server.exe. Hãy chạy .\setup.ps1 -WithLocalModel (hoặc .\setup_local_model.ps1)."
}
if (-not $ModelPath) {
    throw "Không tìm thấy model GGUF. Hãy chạy .\setup.ps1 -WithLocalModel (hoặc .\setup_local_model.ps1)."
}

$argList = @(
    "--model", $ModelPath,
    "--host", $BindHost,
    "--port", "$Port",
    "--ctx-size", "$ContextSize",
    "--n-gpu-layers", "$GpuLayers"
)
if ($Threads -gt 0) { $argList += @("--threads", "$Threads") }

Write-Host "Khởi động llama-server..." -ForegroundColor Yellow
Write-Host "  EXE  : $ServerExe" -ForegroundColor DarkGray
Write-Host "  MODEL: $ModelPath" -ForegroundColor DarkGray
Write-Host "  URL  : $baseUrl" -ForegroundColor DarkGray

$proc = Start-Process -FilePath $ServerExe -ArgumentList $argList -WorkingDirectory $ProjectRoot -PassThru -WindowStyle Normal

$ready = $false
for ($i = 0; $i -lt $StartupTimeoutSec; $i++) {
    Start-Sleep -Seconds 1
    if (Test-ServerReady $baseUrl) { $ready = $true; break }
    if ($proc.HasExited) { break }
}

if (-not $ready) {
    if ($proc.HasExited) {
        throw "llama-server thoát sớm với exit code $($proc.ExitCode). Kiểm tra model/GPU/đường dẫn."
    }
    throw "llama-server chưa sẵn sàng sau $StartupTimeoutSec giây tại $baseUrl."
}

Write-Host "llama-server OK -> $baseUrl" -ForegroundColor Green
Write-Host "PID: $($proc.Id)" -ForegroundColor DarkGray