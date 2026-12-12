@echo off
cd /d "%~dp0"
set PYTHONUTF8=1
powershell.exe -NoProfile -ExecutionPolicy Bypass -File install.ps1 -Remove
if errorlevel 1 pause

