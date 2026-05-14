Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass -Force

$ProjectRoot = "C:\Users\pentavalue\Desktop\egypt-trend-automation"
Set-Location $ProjectRoot

$Python = Join-Path $ProjectRoot ".venv\Scripts\python.exe"

Write-Host ""
Write-Host "=== Egypt Trend Automation Desktop Launcher ===" -ForegroundColor Cyan
Write-Host ""

if (!(Test-Path $Python)) {
    Write-Host "ERROR: .venv Python not found." -ForegroundColor Red
    Write-Host "Expected path: $Python" -ForegroundColor Yellow
    Read-Host "Press Enter to close"
    exit 1
}

Write-Host "[OK] Using Python:" -ForegroundColor Green
Write-Host $Python

Write-Host ""
Write-Host "Checking Streamlit inside .venv..." -ForegroundColor Cyan

& $Python -c "import streamlit; print('streamlit OK')" 2>$null

if ($LASTEXITCODE -ne 0) {
    Write-Host "Streamlit not found inside .venv. Installing..." -ForegroundColor Yellow
    & $Python -m pip install streamlit

    if ($LASTEXITCODE -ne 0) {
        Write-Host "ERROR: Failed to install Streamlit." -ForegroundColor Red
        Read-Host "Press Enter to close"
        exit 1
    }
}

Write-Host "[OK] Streamlit available inside .venv" -ForegroundColor Green

Write-Host ""
Write-Host "Running system validation..." -ForegroundColor Cyan

powershell -NoProfile -ExecutionPolicy Bypass -File "$ProjectRoot\launchers\validate_system.ps1"

if ($LASTEXITCODE -ne 0) {
    Write-Host ""
    Write-Host "WARNING: Validation returned errors. UI will not start." -ForegroundColor Red
    Read-Host "Press Enter to close"
    exit 1
}

Write-Host ""
Write-Host "Starting Streamlit Control Panel..." -ForegroundColor Green
Write-Host ""

& $Python -m streamlit run ui_dashboard.py

Read-Host "Press Enter to close"
