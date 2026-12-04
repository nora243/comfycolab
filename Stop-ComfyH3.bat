@echo off
chcp 65001 >nul
title ComfyUI MiniMax H3 - Tat GPU Colab
powershell.exe -NoLogo -NoProfile -ExecutionPolicy Bypass -File "%~dp0scripts\stop_comfy_h3.ps1"
set "EXIT_CODE=%ERRORLEVEL%"
echo.
pause
exit /b %EXIT_CODE%
