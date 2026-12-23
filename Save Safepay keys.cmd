@echo off
rem Double-click to save the keys of your Safepay test account for the practice site.
powershell.exe -NoLogo -NoProfile -ExecutionPolicy Bypass -File "%~dp0backend\scripts\save_safepay_keys.ps1"
echo.
pause
