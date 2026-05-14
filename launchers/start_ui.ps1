Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass -Force

$ProjectRoot = "C:\Users\pentavalue\Desktop\egypt-trend-automation"
Set-Location $ProjectRoot

$Python = Join-Path $ProjectRoot ".venv\Scripts\python.exe"

if (!(Test-Path $Python)) {
    Write-Host "ERROR: .venv Python not found." -ForegroundColor Red
    exit 1
}

& $Python -m streamlit run ui_dashboard.py
