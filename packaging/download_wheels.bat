@echo off
REM ============================================================
REM  FastRO POS - prepare OFFLINE wheels for building on an
REM  air-gapped machine.
REM  Run ONCE on any internet-connected Windows PC with the same
REM  Python major version as the target build machine:
REM      packaging\download_wheels.bat
REM  Then copy the whole repository (including the "wheels" folder)
REM  to the offline machine and run packaging\build_exe.bat —
REM  it detects the wheels folder automatically (no internet used).
REM  Downloads requirements-dev.txt = runtime deps + pytest + pyinstaller.
REM ============================================================
setlocal
cd /d "%~dp0.."
python --version
pip download -r requirements-dev.txt -d wheels --only-binary=:all: || goto :error
echo SUCCESS: offline wheels saved to the "wheels" folder.
goto :eof

:error
echo FAILED (see messages above)
exit /b 1
