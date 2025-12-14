# Script for running tests in PowerShell
$ErrorActionPreference = "Continue"

# Set UTF-8 encoding
[Console]::OutputEncoding = [System.Text.Encoding]::UTF8
$OutputEncoding = [System.Text.Encoding]::UTF8

# Change to script directory
$scriptDir = Split-Path -Parent $MyInvocation.MyCommand.Path
Set-Location $scriptDir

Write-Host "Running tests..." -ForegroundColor Cyan
Write-Host "Directory: $scriptDir" -ForegroundColor Gray
Write-Host ("-" * 60) -ForegroundColor Gray

# Check if Python is available
$pythonCmd = Get-Command python -ErrorAction SilentlyContinue
if (-not $pythonCmd) {
    Write-Host "Error: Python not found in PATH" -ForegroundColor Red
    Write-Host "Please install Python or add it to PATH" -ForegroundColor Yellow
    exit 1
}

$pythonVersion = python --version 2>&1
Write-Host "Python: $pythonVersion" -ForegroundColor Gray

# Check if pytest is installed
$pytestCheck = python -m pytest --version 2>&1
if ($LASTEXITCODE -ne 0) {
    Write-Host "Warning: pytest may not be installed. Attempting to install..." -ForegroundColor Yellow
    python -m pip install pytest pytest-asyncio pytest-cov pytest-mock aiosqlite -q
} else {
    Write-Host "Pytest: $pytestCheck" -ForegroundColor Gray
}

Write-Host ""

# Build pytest command
$pytestCmd = "python -m pytest tests/ -v --tb=short --cov=app --cov-report=term-missing --cov-report=html --cov-fail-under=70"

Write-Host "Executing: $pytestCmd" -ForegroundColor Gray
Write-Host ""

# Run pytest
& python -m pytest tests/ -v --tb=short --cov=app --cov-report=term-missing --cov-report=html --cov-fail-under=70

$exitCode = $LASTEXITCODE

if ($exitCode -eq 0) {
    Write-Host "`nAll tests passed successfully!" -ForegroundColor Green
    Write-Host "Coverage report saved in htmlcov/index.html" -ForegroundColor Green
    exit 0
} else {
    Write-Host "`nSome tests failed (exit code: $exitCode)" -ForegroundColor Red
    exit $exitCode
}

