; Inno Setup script - Auto Rotate
; Build the exe first: run build_exe.bat
; Then build installer: compile this file with Inno Setup (https://jrsoftware.org/isinfo.php)

#define MyAppName "Auto Rotate"
#define MyAppVersion "1.0"
#define MyAppPublisher "Auto Rotate"
#define MyAppExeName "AutoRotateListener.exe"
#define MyAppAssocName "Auto Rotate Listener"

[Setup]
AppId={{AUTO-ROTATE-2025-D1MINI}
AppName={#MyAppName}
AppVersion={#MyAppVersion}
AppPublisher={#MyAppPublisher}
DefaultDirName={autopf}\{#MyAppName}
DefaultGroupName={#MyAppName}
AllowNoIcons=yes
OutputDir=installer_output
OutputBaseFilename=AutoRotate_Setup
SetupIconFile=
Compression=lz2
SolidCompression=yes
WizardStyle=modern
PrivilegesRequired=admin
; Uncomment to install for current user only (no admin):
; PrivilegesRequired=lowest

[Languages]
Name: "english"; MessagesFile: "compiler:Default.isl"

[Tasks]
Name: "desktopicon"; Description: "{cm:CreateDesktopIcon}"; GroupDescription: "{cm:AdditionalIcons}"; Flags: unchecked
Name: "rundrivers"; Description: "Install USB serial driver (CH340) for D1 Mini"; GroupDescription: "Drivers:"; Flags: checkedonce
Name: "startup"; Description: "Run Auto Rotate when Windows starts"; GroupDescription: "Startup:"; Flags: unchecked

[Files]
; Exe and config - build exe first and put in dist\
Source: "dist\{#MyAppExeName}"; DestDir: "{app}"; Flags: ignoreversion
Source: "config.ini"; DestDir: "{app}"; Flags: ignoreversion
; Optional: put CH341SER.EXE in this project folder to bundle driver
Source: "CH341SER.EXE"; DestDir: "{tmp}\autorotate_driver"; Flags: ignoreversion skipifsourcedoesntexist

[Icons]
Name: "{group}\{#MyAppName}"; Filename: "{app}\{#MyAppExeName}"; Parameters: ""
Name: "{group}\{cm:UninstallProgram,{#MyAppName}}"; Filename: "{uninstallexe}"
Name: "{autodesktop}\{#MyAppName}"; Filename: "{app}\{#MyAppExeName}"; Tasks: desktopicon
Name: "{userstartup}\{#MyAppName}"; Filename: "{app}\{#MyAppExeName}"; Tasks: startup

[Run]
; Run CH340 driver installer if user chose the task and we have the exe
Filename: "{tmp}\autorotate_driver\CH341SER.EXE"; Parameters: "/silent"; StatusMsg: "Installing USB serial driver..."; Tasks: rundrivers; Flags: runhidden waituntilterminated; Check: DriverBundleExists
; Fallback: open driver download page if not bundled
Filename: "https://www.wch.cn/downloads/CH341SER_EXE.html"; Description: "Open CH340 driver download page (if not installed)"; Tasks: rundrivers; Flags: shellexec postinstall skipifsilent; Check: not DriverBundleExists
Filename: "{app}\{#MyAppExeName}"; Description: "Launch {#MyAppName}"; Flags: nowait postinstall skipifsilent

[Code]
function DriverBundleExists: Boolean;
begin
  Result := FileExists(ExpandConstant('{tmp}\autorotate_driver\CH341SER.EXE'));
end;

[UninstallDelete]
Type: filesandordirs; Name: "{app}"
