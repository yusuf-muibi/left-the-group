@echo off
rem Double-click to open the app. The first time it also installs what it needs.
cd /d "%~dp0"
if not exist ".venv\Scripts\left-the-group.exe" (
  echo Setting up, about a minute...
  py -3 -m venv .venv || python -m venv .venv || goto :failed
  ".venv\Scripts\python.exe" -m pip install -q --disable-pip-version-check -e . || goto :failed
)
".venv\Scripts\python.exe" -m left_the_group %*
pause
exit /b

:failed
echo.
echo Setup did not finish. You need Python 3.11 or newer from https://www.python.org/downloads/
pause
exit /b 1
