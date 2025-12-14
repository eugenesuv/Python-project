# Simple test runner for PowerShell
# This version uses direct command execution

$scriptDir = Split-Path -Parent $MyInvocation.MyCommand.Path
Set-Location $scriptDir

Write-Host "Running tests..." -ForegroundColor Cyan
Write-Host ""

# Try to find working Python
$pythonCmd = $null

# Try py launcher first (recommended for Windows)
try {
    $version = & py --version 2>&1
    if ($version -and $version -notmatch "^Python$") {
        $pythonCmd = "py"
        Write-Host "Using: py launcher ($version)" -ForegroundColor Gray
    }
} catch {
    # Ignore
}

# Set test database URL if not set
if (-not $env:TEST_DATABASE_URL) {
    $env:TEST_DATABASE_URL = "postgresql+asyncpg://postgres:postgres@localhost:5432/recommendations_db"
    Write-Host "Using default test DB: recommendations_db" -ForegroundColor Gray
    Write-Host "To use different DB, set: `$env:TEST_DATABASE_URL" -ForegroundColor Yellow
}

# Try full path (MSYS64 Python)
if (-not $pythonCmd -and (Test-Path "D:\Programs\msys64\ucrt64\bin\python.exe")) {
    $version = & "D:\Programs\msys64\ucrt64\bin\python.exe" --version 2>&1
    if ($version -and $version -notmatch "^Python$") {
        $pythonCmd = "D:\Programs\msys64\ucrt64\bin\python.exe"
        Write-Host "Using: $pythonCmd ($version)" -ForegroundColor Gray
    }
}

# Fallback to python
if (-not $pythonCmd) {
    $pythonCmd = "python"
    Write-Host "Using: python (default)" -ForegroundColor Gray
    Write-Host "Warning: May use Windows Store Python which has issues" -ForegroundColor Yellow
}

Write-Host ""

# Run pytest directly
& $pythonCmd -m pytest tests/ -v

if ($LASTEXITCODE -eq 0) {
    Write-Host "`nTests passed!" -ForegroundColor Green
} else {
    Write-Host "`nTests failed!" -ForegroundColor Red
}

exit $LASTEXITCODE

