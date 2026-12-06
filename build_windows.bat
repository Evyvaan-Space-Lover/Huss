@echo off
title Huss Desktop Builder


echo HUSS DESKTOP

echo.
echo Installing dependencies...
python -m pip install -r requirements-desktop.txt

if errorlevel 1 (
    echo Dependency installation failed :(
    pause
    exit /b 1
)

echo.
echo Building Huss...

python -m PyInstaller ^
    --noconfirm ^
    --clean ^
    --windowed ^
    --name Huss ^
    --add-data "web;web" ^
    --collect-all webview ^
    desktop.py

if errorlevel 1 (
    echo.
    echo BUILD FAILED.
    pause
    exit /b 1
)

echo.
echo BUILD COMPLETE
echo Find Huss.exe inside the dist folder.

pause
