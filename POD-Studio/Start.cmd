@echo off
setlocal
cd /d "%~dp0"
set "PYTHONUTF8=1"
set "OPENBLAS_NUM_THREADS=1"
set "PYTHONDONTWRITEBYTECODE=1"
set "RUNPY=python"
python -c "import sys;assert sys.version_info >= (3,10)" >nul 2>&1
if errorlevel 1 set "RUNPY=py -3"
%RUNPY% -c "import sys;assert sys.version_info >= (3,10)" >nul 2>&1
if errorlevel 1 (
  echo Install Python 3.10 or newer before starting POD Studio.
  pause
  exit /b 1
)
%RUNPY% -c "import PIL,openpyxl" >nul 2>&1
if errorlevel 1 (
  echo Missing dependencies. Run this command once in this folder, then reopen Start.cmd
  echo %RUNPY% -m pip install -r requirements.txt
  pause
  exit /b 1
)
echo Leave this window open while using POD Studio. Press Ctrl+C to stop.
%RUNPY% -B studio.py --open
if errorlevel 1 pause
endlocal
