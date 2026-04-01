@echo off
title Telegram Downloader Setup
color 0B

echo.
echo ==========================================
echo    TELEGRAM DOWNLOADER SETUP
echo ==========================================
echo.
echo This will install everything you need to run the downloader.
echo.
pause

echo Checking Python installation...
python --version >nul 2>&1
if %errorlevel% neq 0 (
    echo.
    echo ❌ Python is not installed or not in PATH!
    echo Please install Python from https://python.org
    echo Make sure to check "Add Python to PATH" during installation.
    echo.
    pause
    exit /b 1
)

echo ✅ Python found!
echo.

echo Installing required packages...
echo.
pip install -r requirements.txt

if %errorlevel% neq 0 (
    echo.
    echo ❌ Failed to install some packages!
    echo Please check your internet connection and try again.
    echo.
    pause
    exit /b 1
)

echo.
echo Installing speed booster (cryptg)...
pip install cryptg

echo.
echo ==========================================
echo    SETUP COMPLETE!
echo ==========================================
echo.
echo ✅ All dependencies installed successfully!
echo.
echo NEXT STEPS:
echo 1. Double-click "run.bat" to start the downloader
echo 2. Paste your Telegram link when prompted
echo 3. Enjoy fast downloads!
echo.
echo 💡 TIP: Edit "speed_config.py" to adjust download settings
echo.
echo Press any key to exit...
pause >nul