@echo off
rem Double-click to start everything: Docker, the database, the API and the website.
cd /d "%~dp0"
if "%PORT%"=="" set PORT=8000

curl -s -o nul http://127.0.0.1:%PORT%/ && goto open

docker info >nul 2>&1 && goto database
echo Starting Docker Desktop. This can take a minute...
start "" "%ProgramFiles%\Docker\Docker\Docker Desktop.exe"
set TRIES=0
:wait
ping -n 4 127.0.0.1 >nul
docker info >nul 2>&1 && goto database
set /a TRIES+=1
if %TRIES% lss 60 goto wait
echo Docker didn't start. Open Docker Desktop yourself, then try again.
pause
exit /b 1

:database
docker compose up -d --wait
if errorlevel 1 (
  echo The database didn't start.
  pause
  exit /b 1
)
echo Starting the site. Keep this window open, and close it to stop.
start "" /b cmd /c "ping -n 6 127.0.0.1 >nul & start http://127.0.0.1:%PORT%"
.venv\Scripts\python -m uvicorn app.main:app --port %PORT%
pause
exit /b

:open
echo The site is already running.
start "" http://127.0.0.1:%PORT%
