@echo off
chcp 65001 >nul
title ComfyUI MiniMax H3 - Tai video ve may
powershell.exe -NoLogo -NoProfile -ExecutionPolicy Bypass -File "%~dp0scripts\download_outputs.ps1"
set "EXIT_CODE=%ERRORLEVEL%"
echo.
pause
exit /b %EXIT_CODE%
