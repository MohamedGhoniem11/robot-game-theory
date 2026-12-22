@echo off
cd /d "%~dp0.."
".venv\Scripts\python.exe" "warehouse_live\server.py"
if errorlevel 1 pause
