@echo off
cd /d "%~dp0"
if exist "%~dp0runtime\pythonw.exe" (
    start "" "%~dp0runtime\pythonw.exe" "%~dp0launch.py"
) else (
    start "" "%~dp0runtime\Scripts\pythonw.exe" "%~dp0launch.py"
)
