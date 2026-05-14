Set-Location "$PSScriptRoot\.."

.\launchers\bootstrap.ps1

Write-Host "Starting Production Run..." -ForegroundColor Green

python main.py run
