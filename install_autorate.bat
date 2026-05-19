@echo off
cd /d "%~dp0"
set "EXE=dist\AutoRotate.exe"
set "INSTALL_ROOT=%ProgramFiles%\Auto Rotate"
set "USER_INSTALL=%LOCALAPPDATA%\Auto Rotate"

echo ===== Auto Rotate - Install =====
echo.

if not exist "%EXE%" (
    echo Run build_gui_exe.bat first to create the exe.
    pause
    exit /b 1
)

:: Prefer Program Files (admin), else user folder
mkdir "%INSTALL_ROOT%" 2>nul
if errorlevel 1 (
    set "INSTALL_DIR=%USER_INSTALL%"
    mkdir "%INSTALL_DIR%" 2>nul
) else (
    set "INSTALL_DIR=%INSTALL_ROOT%"
)

echo Installing to: %INSTALL_DIR%
copy /Y "%EXE%" "%INSTALL_DIR%\AutoRotate.exe" >nul

:: Desktop shortcut
set "DESKTOP=%USERPROFILE%\Desktop"
if exist "%DESKTOP%" (
    echo Set WshShell = CreateObject("WScript.Shell") > "%TEMP%\ar_lnk.vbs"
    echo Set lnk = WshShell.CreateShortcut("%DESKTOP%\Auto Rotate.lnk") >> "%TEMP%\ar_lnk.vbs"
    echo lnk.TargetPath = "%INSTALL_DIR%\AutoRotate.exe" >> "%TEMP%\ar_lnk.vbs"
    echo lnk.WorkingDirectory = "%INSTALL_DIR%" >> "%TEMP%\ar_lnk.vbs"
    echo lnk.Save >> "%TEMP%\ar_lnk.vbs"
    cscript //nologo "%TEMP%\ar_lnk.vbs" 2>nul
    del "%TEMP%\ar_lnk.vbs" 2>nul
    echo Shortcut created on Desktop.
)

:: Optional: Run at startup (user can enable from app)
echo.
echo ----- USB driver (for Arduino/sensors) -----
echo If your board is not recognized, download the CH340 driver from:
echo https://www.wch.cn/downloads/CH341SER_EXE.html
set /p OPEN="Open driver page in browser now? (y/n): "
if /i "%OPEN%"=="y" start https://www.wch.cn/downloads/CH341SER_EXE.html

echo.
echo ----- Done -----
echo Run: "%INSTALL_DIR%\AutoRotate.exe"
echo Or use the Desktop shortcut "Auto Rotate".
echo.
echo In the app: Add sensors (COM ports), assign each to a monitor,
echo enable "Run at Windows startup" to run in background.
echo.
pause
