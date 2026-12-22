@echo off
rem Double-click to save a copy of the live database to backend\backups.
powershell.exe -NoLogo -NoProfile -ExecutionPolicy Bypass -File "%~dp0backend\scripts\back_up_live.ps1"
echo.
pause
