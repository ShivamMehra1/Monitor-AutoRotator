@echo off
cd /d "%~dp0"
echo Building Auto Rotate GUI (production exe)...
echo.

python -c "import tkinter" 2>nul || (echo Install Python with tkinter. && pause && exit /b 1)
pip install pyinstaller pyserial pywin32 pystray Pillow --quiet

echo Cleaning old build...
if exist build rd /s /q build
if exist dist rd /s /q dist
mkdir build 2>nul
mkdir build\AutoRotate_GUI 2>nul
mkdir dist 2>nul

pyinstaller --noconfirm --clean AutoRotate_GUI.spec

if exist "dist\AutoRotate.exe" (
    echo.
    echo Done: dist\AutoRotate.exe
    echo Run install_autorate.bat to install and set up startup.
) else (
    echo Build failed.
)
pause
