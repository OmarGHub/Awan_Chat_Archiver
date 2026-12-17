@echo off
REM Awan Chat Archiver - find_python.bat 1.0.0
REM ============================================================
REM  Finds a Python that the build libraries support (3.12, 3.13 or 3.14) and sets PY.
REM  Called by Build_Exe.bat. Newer versions (3.15 and later) are tried last, because the
REM  build tools may not support them yet.
REM ============================================================

set PY=
set "PYCHECK=import sys; sys.exit(0 if (3, 12) <= sys.version_info[:2] <= (3, 14) else 1)"

for %%V in (3.14 3.13 3.12) do (
    if not defined PY py -%%V -c "%PYCHECK%" >nul 2>nul && set "PY=py -%%V"
)
if defined PY goto :found
python -c "%PYCHECK%" >nul 2>nul && set PY=python
if defined PY goto :found
for /d %%D in ("%LOCALAPPDATA%\Programs\Python\Python31*" "%ProgramFiles%\Python31*" "%LOCALAPPDATA%\Python\pythoncore-3.1*") do (
    if not defined PY if exist "%%~D\python.exe" (
        "%%~D\python.exe" -c "%PYCHECK%" >nul 2>nul && set PY="%%~D\python.exe"
    )
)
if defined PY goto :found

echo Python 3.12, 3.13 or 3.14 was not found on this computer.
echo With the Python install manager:  py install 3.14
echo Or from https://www.python.org/downloads/ (tick "Add python.exe to PATH").
goto :eof

:found
echo Using Python: %PY%
goto :eof
