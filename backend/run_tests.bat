@echo off
chcp 65001 >nul
cd /d %~dp0
python -m pytest tests/ -v --tb=short --cov=app --cov-report=term-missing --cov-report=html --cov-fail-under=70
if %ERRORLEVEL% EQU 0 (
    echo.
    echo Все тесты прошли успешно!
    echo Отчет о покрытии сохранен в htmlcov/index.html
) else (
    echo.
    echo Некоторые тесты не прошли
    exit /b 1
)




