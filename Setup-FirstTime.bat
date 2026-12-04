@echo off
chcp 65001 >nul
title ComfyUI MiniMax H3 - Cai dat lan dau
powershell.exe -NoLogo -NoProfile -ExecutionPolicy Bypass -File "%~dp0scripts\setup_first_time.ps1"
set "EXIT_CODE=%ERRORLEVEL%"
echo.
if not "%EXIT_CODE%"=="0" (
    echo [LOI] Qua trinh cai dat ket thuc voi ma loi %EXIT_CODE%.
)
pause
exit /b %EXIT_CODE%
