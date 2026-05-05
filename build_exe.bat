@echo off
REM ========================================================================
REM  Magnetismus Chain Solver — standalone Windows EXE build script
REM
REM  Produces: dist\MagnetismusChainSolver.exe
REM  Run from: chain_solver\ directory
REM ========================================================================
setlocal
cd /d "%~dp0"

echo.
echo === [1/5] Python check ===
python --version || (echo Python nicht gefunden. & exit /b 1)

echo.
echo === [2/5] Install/update build dependencies ===
python -m pip install --upgrade pip --quiet
python -m pip install --upgrade pyinstaller pillow --quiet
if errorlevel 1 (echo pip install fehlgeschlagen. & exit /b 1)

echo.
echo === [3/5] Generate icon assets ===
python make_chain_icon.py
if errorlevel 1 (echo Icon-Generierung fehlgeschlagen. & exit /b 1)

echo.
echo === [4/5] Run full test suite (must pass before build) ===
cd ..
python -m pytest chain_solver\tests\ -q --tb=short
if errorlevel 1 (
    echo TESTS FAILED - Build aborted.
    exit /b 1
)
cd chain_solver

echo.
echo === [5/5] Build EXE with PyInstaller ===
python -m PyInstaller --noconfirm --clean ChainSolver.spec
if errorlevel 1 (echo PyInstaller-Build fehlgeschlagen. & exit /b 1)

echo.
echo ========================================================================
echo  DONE.
echo  Result: chain_solver\dist\MagnetismusChainSolver.exe
echo ========================================================================
echo.
endlocal
