@echo off
chcp 65001 >nul
title ComfyUI MiniMax H3 - Google Colab Launcher
powershell.exe -NoLogo -NoProfile -ExecutionPolicy Bypass -File "%~dp0scripts\start_comfy_h3.ps1"
set "EXIT_CODE=%ERRORLEVEL%"
if not "%EXIT_CODE%"=="0" (
    echo.
    echo [LOI] Script dung voi ma loi %EXIT_CODE%. Kiem tra thong bao phia tren.
    pause
)
exit /b %EXIT_CODE%
