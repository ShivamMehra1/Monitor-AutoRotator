@echo off
REM Build AutoRotateListener.exe with PyInstaller
REM Requires: pip install pyinstaller pyserial pywin32

echo Checking Python...
python --version || ( echo Install Python from python.org && pause && exit /b 1 )

echo Installing build dependencies...
pip install pyinstaller pyserial pywin32 --quiet

echo Building exe...
pyinstaller --noconfirm AutoRotate.spec

if exist "dist\AutoRotateListener.exe" (
    echo.
    echo Done. EXE: dist\AutoRotateListener.exe
    echo Copy config.ini next to the exe for default COM port and display.
) else (
    echo Build failed.
)
pause
