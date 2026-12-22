@echo off
title Aero Glass Clicker - Launcher
color 0B

:: Navigate to the exact folder where this .bat file is saved
cd /d "%~dp0"

echo.
echo  =======================================================
echo     [⚡] AERO GLASS CLICKER - LIQUID GLASS EDITION
echo  =======================================================
echo.

:: 1. Verify Python is installed
py --version >nul 2>&1
if %errorlevel% neq 0 (
    color 0C
    echo  [!] ERROR: Python was not found in your Windows PATH!
    echo      Please make sure Python 3.12+ is installed.
    echo.
    pause
    exit /b
)

:: 2. Verify aero_glass_compact.py exists in this folder
if not exist "aero_glass_compact.py" (
    color 0C
    echo  [!] ERROR: "aero_glass_compact.py" not found!
    echo      Keep START.bat and aero_glass_compact.py in the same folder.
    echo.
    pause
    exit /b
)

:: 3. Check & auto-install Pillow and pynput if missing
echo  [*] Checking required modules (Pillow, pynput)...
python -c "import PIL, pynput" >nul 2>&1
if %errorlevel% neq 0 (
    echo  [+] First-time setup: Installing Pillow and pynput...
    py -m pip install --upgrade pip pillow pynput
)

:: 4. Launch the Floating GUI silently without keeping CMD open
echo  [*] Launching Floating Liquid Glass HUD...
start "" py "aero_glass_compact.py"

timeout /t 1 >nul
exit