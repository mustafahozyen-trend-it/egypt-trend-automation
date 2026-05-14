Write-Host ""
Write-Host "=== Egypt Trend Automation Bootstrap ===" -ForegroundColor Cyan
Write-Host ""

Set-Location "$PSScriptRoot\.."

if (!(Test-Path ".\.venv")) {
    Write-Host "ERROR: .venv not found" -ForegroundColor Red
    exit 1
}

Write-Host "[OK] Virtual environment found"

.\.venv\Scripts\Activate.ps1

if (!(Test-Path ".\main.py")) {
    Write-Host "ERROR: main.py not found" -ForegroundColor Red
    exit 1
}

Write-Host "[OK] main.py found"

if (!(Test-Path ".\ui_dashboard.py")) {
    Write-Host "ERROR: ui_dashboard.py not found" -ForegroundColor Red
    exit 1
}

Write-Host "[OK] ui_dashboard.py found"

python -m py_compile main.py
if ($LASTEXITCODE -ne 0) {
    Write-Host "ERROR: main.py syntax invalid" -ForegroundColor Red
    exit 1
}

Write-Host "[OK] main.py syntax valid"

python -m py_compile ui_dashboard.py
if ($LASTEXITCODE -ne 0) {
    Write-Host "ERROR: ui_dashboard.py syntax invalid" -ForegroundColor Red
    exit 1
}

Write-Host "[OK] ui_dashboard.py syntax valid"

Write-Host ""
Write-Host "Bootstrap validation completed successfully." -ForegroundColor Green
Write-Host ""
