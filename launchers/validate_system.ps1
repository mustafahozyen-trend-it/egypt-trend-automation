$ErrorActionPreference = "Continue"

Set-Location "$PSScriptRoot\.."

Write-Host ""
Write-Host "=== Egypt Trend Automation - Full System Validation ===" -ForegroundColor Cyan
Write-Host ""

$Python = ".\.venv\Scripts\python.exe"

function Show-Result($Name, $Ok, $Details = "") {
    if ($Ok) {
        Write-Host "[OK]   $Name" -ForegroundColor Green
    }
    else {
        Write-Host "[FAIL] $Name" -ForegroundColor Red
    }

    if ($Details -ne "") {
        Write-Host "       $Details" -ForegroundColor DarkGray
    }
}

Write-Host "=== Environment Check ===" -ForegroundColor Cyan

Show-Result ".venv exists" (Test-Path ".\.venv")
Show-Result "venv python exists" (Test-Path $Python)
Show-Result "main.py exists" (Test-Path ".\main.py")
Show-Result "ui_dashboard.py exists" (Test-Path ".\ui_dashboard.py")

Write-Host ""
Write-Host "=== Python Syntax Check ===" -ForegroundColor Cyan

& $Python -m py_compile .\main.py
Show-Result "main.py syntax" ($LASTEXITCODE -eq 0)

& $Python -m py_compile .\ui_dashboard.py
Show-Result "ui_dashboard.py syntax" ($LASTEXITCODE -eq 0)

if (Test-Path ".\src\modules\ui_runtime_actions.py") {
    & $Python -m py_compile .\src\modules\ui_runtime_actions.py
    Show-Result "ui_runtime_actions.py syntax" ($LASTEXITCODE -eq 0)
}
else {
    Show-Result "ui_runtime_actions.py exists" $false
}

Write-Host ""
Write-Host "=== Dependency Check ===" -ForegroundColor Cyan

& $Python -c "import aiohttp; print('aiohttp OK')" 2>$null
Show-Result "aiohttp installed" ($LASTEXITCODE -eq 0)

& $Python -c "import streamlit; print('streamlit OK')" 2>$null
Show-Result "streamlit installed" ($LASTEXITCODE -eq 0)

& $Python -c "import pytest; print('pytest OK')" 2>$null
Show-Result "pytest installed" ($LASTEXITCODE -eq 0)

Write-Host ""
Write-Host "=== main.py CLI Command Check ===" -ForegroundColor Cyan

$Commands = @(
    "run",
    "dry-run",
    "ui-save",
    "ui-save-and-run",
    "ui-save-and-close"
)

foreach ($cmd in $Commands) {
    & $Python .\main.py $cmd --help *> $null
    Show-Result "main.py command: $cmd" ($LASTEXITCODE -eq 0)
}

Write-Host ""
Write-Host "=== UI Button Text Check ===" -ForegroundColor Cyan

$UI = Get-Content .\ui_dashboard.py -Raw -Encoding UTF8

$Buttons = @{
    "Run Production" = "Run Production"
    "Run Dry Run" = "Run Dry Run"
    "Refresh" = "Refresh"
    "Validate System" = "Validate System"
    "Run Tests" = "Run Tests"
    "Save" = "Save"
    "Save and Run" = "Save & Run"
    "Save and Close" = "Save & Close"
    "Approve Output" = "Approve Output"
    "Reject Output" = "Reject Output"
    "Export Client Report" = "Export Client Report"
    "Open Run Folder" = "Open Run Folder"
    "Open Image Folder" = "Open Image Folder"
    "Open Video Folder" = "Open Video Folder"
}

foreach ($button in $Buttons.GetEnumerator()) {
    Show-Result "UI button: $($button.Key)" ($UI.Contains($button.Value))
}

Write-Host ""
Write-Host "=== Artifact Folder Check ===" -ForegroundColor Cyan

Show-Result "artifacts/runs exists" (Test-Path ".\artifacts\runs")
Show-Result "artifacts/reports exists" (Test-Path ".\artifacts\reports")
Show-Result "artifacts/ui_state exists" (Test-Path ".\artifacts\ui_state")

Write-Host ""
Write-Host "=== Pytest Check ===" -ForegroundColor Cyan

& $Python -m pytest -q
Show-Result "pytest test suite" ($LASTEXITCODE -eq 0)

Write-Host ""
Write-Host "=== Validation Completed ===" -ForegroundColor Cyan
