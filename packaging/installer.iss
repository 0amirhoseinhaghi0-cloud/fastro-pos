; ==================================================================
;  FastRO POS - Windows installer (Inno Setup 6)
;  Compile AFTER running packaging\build_exe.bat:
;     ISCC.exe packaging\installer.iss
;  Output: packaging\Output\FastROPOS-Setup-1.0.0.exe
;
;  NOTE: application data (database, product images, backups, logs)
;  is stored in %LOCALAPPDATA%\FastROPOS — never inside the install
;  folder — so upgrading or uninstalling never deletes business data.
; ==================================================================

#define MyAppName "FastRO POS"
#define MyAppVersion "1.0.0"
#define MyAppPublisher "FastRO"
#define MyAppExeName "FastROPOS.exe"

[Setup]
AppId={{8E4A63D2-2B77-4F55-9C1A-F3D5567B9F01}}
AppName={#MyAppName}
AppVersion={#MyAppVersion}
AppPublisher={#MyAppPublisher}
DefaultDirName={autopf}\FastROPOS
DefaultGroupName={#MyAppName}
UninstallDisplayIcon={app}\{#MyAppExeName}
OutputDir=Output
OutputBaseFilename=FastROPOS-Setup-{#MyAppVersion}
Compression=lzma2/max
SolidCompression=yes
WizardStyle=modern
ArchitecturesInstallIn64BitMode=x64compatible
MinVersion=10.0
; business data must survive uninstall — we never touch LocalAppData

[Tasks]
Name: "desktopicon"; Description: "ایجاد میان‌بر روی دسکتاپ"; \
    GroupDescription: "میان‌برها:"

[Files]
Source: "..\dist\FastROPOS\*"; DestDir: "{app}"; \
    Flags: recursesubdirs createallsubdirs ignoreversion

[Dirs]
; nothing created here on purpose — data dirs are created by the app
; in %LOCALAPPDATA%\FastROPOS on first run

[Icons]
Name: "{group}\{#MyAppName}"; Filename: "{app}\{#MyAppExeName}"
Name: "{group}\Uninstall {#MyAppName}"; Filename: "{uninstallexe}"
Name: "{autodesktop}\{#MyAppName}"; Filename: "{app}\{#MyAppExeName}"; \
    Tasks: desktopicon

[Run]
Filename: "{app}\{#MyAppExeName}"; Description: "اجرای {#MyAppName}"; \
    Flags: nowait postinstall skipifsilent

[Messages]
SetupAppTitle=نصب {#MyAppName}
SetupWindowTitle=نصب {#MyAppName} - نسخه {#MyAppVersion}
SelectDirDesc=انتخاب محل نصب
SelectDirLabel3=برنامه در پوشه زیر نصب خواهد شد.
ReadyLabel1=آماده نصب است.
FinishedLabelNoIcons=[name] نصب شد.
FinishedLabel=[name] نصب شد.
