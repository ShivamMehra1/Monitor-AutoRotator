@echo off
REM One-click setup: build exe (if needed), install to Program Files, install drivers, set defaults
REM Run as Administrator for full install (copy to Program Files and install driver).

set "BUILD=dist\AutoRotateListener.exe"

echo ===== Auto Rotate - Install =====
echo.

if not exist "%BUILD%" (
    echo Building exe first...
    call build_exe.bat
    if not exist "%BUILD%" (
        echo Build failed. Exiting.
        pause
        exit /b 1
    )
)

echo.
set "INSTALL_DIR=%ProgramFiles%\Auto Rotate"
mkdir "%INSTALL_DIR%" 2>nul
if errorlevel 1 (
    set "INSTALL_DIR=%LOCALAPPDATA%\Auto Rotate"
    echo (No admin - installing to user folder)
)
mkdir "%INSTALL_DIR%" 2>nul
echo Installing to: %INSTALL_DIR%
copy /Y "%BUILD%" "%INSTALL_DIR%\AutoRotateListener.exe" >nul
copy /Y "config.ini" "%INSTALL_DIR%\config.ini" >nul

echo Created shortcut on Desktop (if possible).
set "DESKTOP=%USERPROFILE%\Desktop"
if exist "%DESKTOP%" (
    echo Set WshShell = CreateObject("WScript.Shell") > "%TEMP%\mklnk.vbs"
    echo Set lnk = WshShell.CreateShortcut("%DESKTOP%\Auto Rotate.lnk") >> "%TEMP%\mklnk.vbs"
    echo lnk.TargetPath = "%INSTALL_DIR%\AutoRotateListener.exe" >> "%TEMP%\mklnk.vbs"
    echo lnk.WorkingDirectory = "%INSTALL_DIR%" >> "%TEMP%\mklnk.vbs"
    echo lnk.Save >> "%TEMP%\mklnk.vbs"
    cscript //nologo "%TEMP%\mklnk.vbs" 2>nul
    del "%TEMP%\mklnk.vbs" 2>nul
)

echo.
echo ----- USB driver (CH340) for D1 Mini -----
echo If your D1 Mini is not recognized as a COM port, install the driver.
powershell -ExecutionPolicy Bypass -File "%~dp0install_drivers.ps1"

echo.
echo ----- Done -----
echo Run: "%INSTALL_DIR%\AutoRotateListener.exe"
echo Or use the Desktop shortcut "Auto Rotate".
echo.
pause
