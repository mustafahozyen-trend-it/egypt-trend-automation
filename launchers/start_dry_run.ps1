Set-Location "$PSScriptRoot\.."

.\launchers\bootstrap.ps1

Write-Host "Starting Dry Run..." -ForegroundColor Yellow

python main.py dry-run
