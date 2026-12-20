@echo off
REM ============================================================
REM  FastRO POS - build the Windows EXE bundle
REM  Requirements: Windows 10/11 x64, Python 3.10-3.12 installed
REM  Run from the repository root:  packaging\build_exe.bat
REM
REM  OFFLINE builds: if a "wheels" folder exists in the repo root
REM  (created once by packaging\download_wheels.bat on a connected
REM  PC), all packages are installed from it with --no-index and no
REM  internet is used at any step.
REM ============================================================
setlocal
cd /d "%~dp0.."

echo [1/4] Creating build virtual environment...
python -m venv .venv-build || goto :error
call .venv-build\Scripts\activate.bat

set OFFLINE=
if exist wheels (
    set OFFLINE=1
    echo [2/4] Installing dependencies OFFLINE from wheels\ ...
    python -m pip install --no-index --find-links wheels -r requirements-dev.txt || goto :error
) else (
    echo [2/4] Installing dependencies (internet required)...
    python -m pip install --upgrade pip || goto :error
    pip install -r requirements-dev.txt || goto :error
)
REM requirements-dev.txt = requirements.txt + pytest + pyinstaller

echo [3/4] Running the automated test suite...
python -m pytest tests/ -q || goto :error

echo [4/4] Building EXE with PyInstaller...
pyinstaller packaging\fastro_pos.spec --noconfirm --distpath dist --workpath build || goto :error

echo.
echo SUCCESS: dist\FastROPOS\FastROPOS.exe
echo Next step: compile packaging\installer.iss with Inno Setup to produce the installer.
goto :eof

:error
echo BUILD FAILED (see messages above)
exit /b 1
