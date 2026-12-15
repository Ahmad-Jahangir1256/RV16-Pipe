@echo off
cd /d "%~dp0"
python ui\launch_ui.py
if errorlevel 1 pause
