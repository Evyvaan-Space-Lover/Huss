@echo off
setlocal
title Huss Desktop Builder

echo Huss Desktop Builder

echo Installing dependencies...
python -m pip install -r requirements-desktop.txt
if errorlevel 1 exit /b 1

echo Building Huss...
python -m PyInstaller --noconfirm --clean --windowed --name Huss --add-data "web;web" --collect-submodules core --collect-submodules webview desktop.py
if errorlevel 1 exit /b 1

echo BUILD COMPLETE
echo Find Huss.exe inside the dist folder.
pause
