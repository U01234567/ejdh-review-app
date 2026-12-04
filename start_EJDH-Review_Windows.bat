@echo off
rem start_EJDH-Review for Windows: double-click this file.
rem Finds Python 3.12 or newer, then runs scripts\start.py: updates, packages, and the app.
cd /d "%~dp0"
rem "python" first, so the Python on your PATH wins; "py" (the Windows launcher) only when there is none.
for %%P in (python py) do (
    %%P -c "import sys; sys.exit(sys.version_info < (3, 12))" >nul 2>&1 && (%%P scripts\start.py & goto :end)
)
echo Python 3.12 or newer was not found. Install it from https://www.python.org/downloads/
echo (tick "Add python.exe to PATH"), then double-click this file again.
:end
pause
