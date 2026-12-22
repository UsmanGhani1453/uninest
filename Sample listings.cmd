@echo off
rem Double-click to add or remove the marked sample listings on the live site.
powershell.exe -NoLogo -NoProfile -ExecutionPolicy Bypass -File "%~dp0backend\scripts\sample_listings_live.ps1"
echo.
pause
