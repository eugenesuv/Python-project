# Fixed test runner - uses full path to Python
$scriptDir = Split-Path -Parent $MyInvocation.MyCommand.Path
Set-Location $scriptDir

Write-Host "Running tests..." -ForegroundColor Cyan
Write-Host ""

# Try to find the correct Python
$pythonPaths = @(
    "D:\Programs\msys64\ucrt64\bin\python.exe",
    "python.exe",
    "py.exe"
)

$pythonCmd = $null
foreach ($path in $pythonPaths) {
    if (Test-Path $path) {
        $version = & $path --version 2>&1
        if ($version -and $version -notmatch "^Python$") {
            $pythonCmd = $path
            Write-Host "Using Python: $path" -ForegroundColor Gray
            Write-Host "Version: $version" -ForegroundColor Gray
            break
        }
    } else {
        # Try as command
        try {
            $version = & $path --version 2>&1
            if ($version -and $version -notmatch "^Python$") {
                $pythonCmd = $path
                Write-Host "Using Python: $path" -ForegroundColor Gray
                Write-Host "Version: $version" -ForegroundColor Gray
                break
            }
        } catch {
            continue
        }
    }
}

if (-not $pythonCmd) {
    Write-Host "Error: Could not find working Python installation" -ForegroundColor Red
    Write-Host "Please install Python or fix PATH" -ForegroundColor Yellow
    exit 1
}

Write-Host ""

# Check if pytest is installed
$pytestCheck = & $pythonCmd -m pytest --version 2>&1
if ($LASTEXITCODE -ne 0) {
    Write-Host "Installing pytest and dependencies..." -ForegroundColor Yellow
    & $pythonCmd -m pip install pytest pytest-asyncio pytest-cov pytest-mock aiosqlite -q
}

Write-Host ""
Write-Host "Running tests..." -ForegroundColor Cyan
Write-Host ("-" * 60) -ForegroundColor Gray

# Run pytest
& $pythonCmd -m pytest tests/ -v --tb=short

$exitCode = $LASTEXITCODE

Write-Host ""
if ($exitCode -eq 0) {
    Write-Host "All tests passed!" -ForegroundColor Green
} else {
    Write-Host "Some tests failed (exit code: $exitCode)" -ForegroundColor Red
}

exit $exitCode



