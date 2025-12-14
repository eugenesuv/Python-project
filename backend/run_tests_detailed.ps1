# Detailed test runner with coverage
$scriptDir = Split-Path -Parent $MyInvocation.MyCommand.Path
Set-Location $scriptDir

Write-Host "=" * 60 -ForegroundColor Cyan
Write-Host "Running tests with coverage..." -ForegroundColor Cyan
Write-Host "=" * 60 -ForegroundColor Cyan
Write-Host ""

# Run with full coverage report
python -m pytest tests/ `
    -v `
    --tb=short `
    --cov=app `
    --cov-report=term-missing `
    --cov-report=html `
    --cov-fail-under=70

$exitCode = $LASTEXITCODE

Write-Host ""
Write-Host ("=" * 60) -ForegroundColor Cyan

if ($exitCode -eq 0) {
    Write-Host "SUCCESS: All tests passed!" -ForegroundColor Green
    Write-Host "Coverage report: htmlcov/index.html" -ForegroundColor Green
} else {
    Write-Host "FAILED: Some tests did not pass" -ForegroundColor Red
    Write-Host "Exit code: $exitCode" -ForegroundColor Red
}

exit $exitCode

