@echo off
cd /d "%~dp0"
set PYTHONUTF8=1
start "" ".venv\Scripts\pythonw.exe" studio.py
if errorlevel 1 pause

