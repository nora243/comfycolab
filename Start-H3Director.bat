@echo off
chcp 65001 >nul
set PYTHONUTF8=1
cd /d "%~dp0"

where python >nul 2>&1
if errorlevel 1 (
    echo [LOI] Khong tim thay Python trong PATH. Hay cai Python 3.10+ truoc.
    pause
    exit /b 1
)

python "%~dp0h3_director\app.py"
if errorlevel 1 (
    echo.
    echo [LOI] Ung dung dong bat thuong (ExitCode=%errorlevel%).
    pause
)
