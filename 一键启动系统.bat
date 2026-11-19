@echo off
cd /d "%~dp0"
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "%~dp0takeout\scripts\launch_system.ps1" %*
if %errorlevel% neq 0 (
    echo.
    pause
    exit /b %errorlevel%
)
