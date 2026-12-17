@echo off
setlocal
REM Awan Chat Archiver - Build_Exe.bat 1.1.0

REM ============================================================
REM  Builds Awan Chat Archiver as a Windows program (no Python needed where it runs).
REM
REM  Like the other Awan build kits: extract Awan_Chat_Archiver_Build_Kit_<version>.zip over your
REM  build folder (replace the files, keep .venv), then run this file there.
REM  Everything stays in this folder:
REM    .venv\     the build libraries (kept between versions: faster builds)
REM    dist\      the built program
REM    output\    Awan_Chat_Archiver_<version>.zip          runs without installing
REM               Awan_Chat_Archiver_Setup_<version>.exe    setup file (needs Inno Setup 6 here)
REM               and a .sha256 file next to each
REM
REM  Options:  Build_Exe.bat /public    public release (no version note in the window)
REM            Build_Exe.bat /upgrade   update the build libraries on purpose
REM
REM  Needs Python 3.12 to 3.14 on THIS computer only, and an internet
REM  connection the first time. Takes a few minutes.
REM ============================================================

cd /d "%~dp0"
set "BUILD=%~dp0"
if "%BUILD:~-1%"=="\" set "BUILD=%BUILD:~0,-1%"

set "PUBLIC="
set "UPG="
for %%A in (%*) do (
    if /i "%%~A"=="/public" set "PUBLIC=--public"
    if /i "%%~A"=="/upgrade" set "UPG=--upgrade"
)

if exist "%BUILD%\.venv\Scripts\python.exe" goto :venv_ready
call "%~dp0build\find_python.bat"
if not defined PY (
    pause
    exit /b 2
)
echo Creating the build environment in %BUILD%\.venv ...
%PY% -m venv "%BUILD%\.venv"
if errorlevel 1 (
    echo Could not create the build environment. See the message above.
    goto :failed
)
:venv_ready
set "VPY=%BUILD%\.venv\Scripts\python.exe"

echo.
echo Checking the build libraries (the first time installs them: a few minutes)...
if defined UPG "%VPY%" -m pip install --disable-pip-version-check --upgrade pip >nul
"%VPY%" -m pip install --disable-pip-version-check %UPG% -r requirements.txt -r requirements-build.txt
if errorlevel 1 (
    echo Installing the libraries failed. Check the internet connection and try again.
    goto :failed
)

set "AWAN_ISCC="
for %%I in ("%ProgramFiles(x86)%\Inno Setup 6\ISCC.exe" "%ProgramFiles%\Inno Setup 6\ISCC.exe" "%LOCALAPPDATA%\Programs\Inno Setup 6\ISCC.exe") do (
    if not defined AWAN_ISCC if exist "%%~I" set "AWAN_ISCC=%%~I"
)

"%VPY%" build\build.py --build-dir "%BUILD%" %PUBLIC%
if errorlevel 1 goto :failed

echo.
echo Finished. The files are in %BUILD%\output
start "" "%BUILD%\output"
pause
exit /b 0

:failed
echo.
echo The build did not finish - see the messages above.
pause
exit /b 2
