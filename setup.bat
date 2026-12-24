@echo off
cd /d "%~dp0"
echo Setting up probability-api in %cd%
if not exist ".venv\Scripts\python.exe" py -m venv .venv
if not exist ".venv\Scripts\python.exe" python -m venv .venv
if not exist ".venv\Scripts\python.exe" goto fail
".venv\Scripts\python.exe" -m pip install fastapi uvicorn numpy scipy pytest
if errorlevel 1 goto fail
".venv\Scripts\python.exe" -c "import fastapi, uvicorn, numpy, scipy, pytest"
if errorlevel 1 goto fail
echo.
echo Setup complete
pause
exit /b 0
:fail
echo.
echo Setup FAILED - check the text above for the problem
pause
exit /b 1
