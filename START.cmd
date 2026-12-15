@echo off
chcp 65001 >nul
setlocal
cd /d "%~dp0"
py -3 -c "import sys;sys.exit(sys.version_info[:2] < (3,9))" >nul 2>&1
if not errorlevel 1 (
  py -3 -X utf8 bot.py
  goto done
)
python -c "import sys;sys.exit(sys.version_info[:2] < (3,9))" >nul 2>&1
if not errorlevel 1 (
  python -X utf8 bot.py
  goto done
)
echo Install Python 3.9+ from https://www.python.org/downloads/windows/ and enable Add Python to PATH.
:done
pause
