@echo off
setlocal
cd /d "%~dp0" || exit /b 1
set "PYTHONPATH=%CD%\src"
set "PYTHONUTF8=1"
set "PY=.venv\Scripts\python.exe"
if not exist "%PY%" set "PY=..\Pixel-Bot\.venv\Scripts\python.exe"
if not exist "%PY%" set "PY=python"
"%PY%" manual_tests\nemotron_demo.py
set "RESULT=%ERRORLEVEL%"
pause
exit /b %RESULT%
