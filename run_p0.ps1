# Chay P0 baseline tren 3 bo eval bang model local (GGUF, llama-server tu bat).
#
# - Ghi dan vao CSV sau MOI cau -> dut giua chung chi can chay lai script nay
#   (co --resume, se bo qua cau da cham xong).
# - Khong doi cau hinh san pham: chi ep provider=local, tat cache, 1 worker.
# - Chay: powershell -NoProfile -ExecutionPolicy Bypass -File .\run_p0.ps1
#   hoac: .\run_p0.ps1   (trong PowerShell)
$ErrorActionPreference = "Continue"
$env:PYTHONUTF8 = "1"
$env:PYTHONUNBUFFERED = "1"
Set-Location $PSScriptRoot

$py = Join-Path $PSScriptRoot ".venv\Scripts\python.exe"

# Thu tu uu tien: hinh hoc (uu tien so 1 cua du an) -> hard -> mix100
$sets = @(
    @{ name = "geometry"; csv = "data\evaluation\rag_eval_geometry.csv" },
    @{ name = "hard";     csv = "data\evaluation\rag_eval_hard.csv"     },
    @{ name = "mix100";   csv = "data\evaluation\rag_eval_100.csv"      }
)

$startAll = Get-Date
Write-Host "=== P0 BAT DAU $($startAll.ToString('yyyy-MM-dd HH:mm:ss')) ===" -ForegroundColor Cyan

foreach ($s in $sets) {
    $t0 = Get-Date
    Write-Host ""
    Write-Host "=== $($s.name.ToUpper()) | bat dau $($t0.ToString('HH:mm:ss')) ===" -ForegroundColor Cyan

    & $py evaluate_rag.py `
        --eval-csv   $s.csv `
        --limit      0 `
        --provider   local `
        --no-cache `
        --workers    1 `
        --resume `
        --output      "data\evaluation\baseline_$($s.name).json" `
        --predictions "data\evaluation\baseline_$($s.name).csv"

    $dt = (Get-Date) - $t0
    Write-Host ("=== {0} | xong {1} | mat {2:N0} phut | exit={3} ===" -f `
        $s.name.ToUpper(), (Get-Date).ToString("HH:mm:ss"), $dt.TotalMinutes, $LASTEXITCODE) -ForegroundColor Green
}

$total = (Get-Date) - $startAll
Write-Host ""
Write-Host ("=== P0 HOAN TAT | tong {0:N0} phut ===" -f $total.TotalMinutes) -ForegroundColor Green
