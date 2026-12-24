@echo off
setlocal
cd /d "%~dp0"
set "PROBLEMS="
echo Installing tools for probability-api
echo.

if not exist ".venv\Scripts\python.exe" goto novenv

echo [1/5] Python libraries
".venv\Scripts\python.exe" -m pip install --only-binary=:all: sqlalchemy alembic "psycopg[binary]" httpx pydantic-settings redis pandas scikit-learn pytest-asyncio
if errorlevel 1 set "PROBLEMS=%PROBLEMS% python-libraries"

echo.
echo [2/5] VS Code extension: Python
where code >nul 2>nul
if errorlevel 1 goto nocode
call code --install-extension ms-python.python
if errorlevel 1 set "PROBLEMS=%PROBLEMS% vscode-extension"
goto winget
:nocode
set "PROBLEMS=%PROBLEMS% vscode-extension"

:winget
where winget >nul 2>nul
if errorlevel 1 goto nowinget

echo.
echo [3/5] Git
where git >nul 2>nul
if not errorlevel 1 goto hasgit
winget install -e --id Git.Git --source winget
if errorlevel 1 set "PROBLEMS=%PROBLEMS% git"
goto node
:hasgit
echo Already installed

:node
echo.
echo [4/5] Node.js LTS
where node >nul 2>nul
if not errorlevel 1 goto hasnode
winget install -e --id OpenJS.NodeJS.LTS --source winget
if errorlevel 1 set "PROBLEMS=%PROBLEMS% nodejs"
goto docker
:hasnode
echo Already installed

:docker
echo.
echo [5/5] Docker Desktop
where docker >nul 2>nul
if not errorlevel 1 goto hasdocker
echo Docker runs the database later. It is large and may need a restart.
choice /c YN /m "Install Docker Desktop now"
if errorlevel 2 goto skipdocker
winget install -e --id Docker.DockerDesktop --source winget
if errorlevel 1 set "PROBLEMS=%PROBLEMS% docker"
goto done
:hasdocker
echo Already installed
goto done
:skipdocker
echo Skipped. Run this file again to add it later.
goto done

:nowinget
set "PROBLEMS=%PROBLEMS% winget-missing"
goto done

:novenv
echo The .venv folder is missing. Run setup.bat first.
pause
exit /b 1

:done
echo.
if defined PROBLEMS goto bad
echo All done
pause
exit /b 0
:bad
echo Finished, but these had a problem:%PROBLEMS%
echo Check the text above for the problem.
pause
exit /b 1
