; Inno Setup script for HyperNovelTranslator (Windows installer).
; Build the app first (scripts/build.ps1) so dist\HyperNovelTranslator exists, then:
;   "C:\Program Files (x86)\Inno Setup 6\ISCC.exe" /DMyAppVersion=0.0.1 packaging\installer.iss
; Output: dist\HyperNovelTranslator-Setup-<version>.exe

#ifndef MyAppVersion
  #define MyAppVersion "0.0.1"
#endif

#define MyAppName "HyperNovelTranslator"
#define MyAppExeName "HyperNovelTranslator.exe"
#define MyAppPublisher "HyperNovelTranslator"

[Setup]
AppId={{B7E5F2A1-3C4D-4E5F-A6B7-C8D9E0F1A2B3}
AppName={#MyAppName}
AppVersion={#MyAppVersion}
AppPublisher={#MyAppPublisher}
DefaultDirName={autopf}\{#MyAppName}
DefaultGroupName={#MyAppName}
DisableProgramGroupPage=yes
OutputDir=..\dist
OutputBaseFilename={#MyAppName}-Setup-{#MyAppVersion}
Compression=lzma2
SolidCompression=yes
WizardStyle=modern
ArchitecturesInstallIn64BitMode=x64compatible
PrivilegesRequiredOverridesAllowed=dialog
UninstallDisplayIcon={app}\{#MyAppExeName}

[Languages]
Name: "russian"; MessagesFile: "compiler:Languages\Russian.isl"
Name: "english"; MessagesFile: "compiler:Default.isl"

[Tasks]
Name: "desktopicon"; Description: "{cm:CreateDesktopIcon}"; GroupDescription: "{cm:AdditionalIcons}"; Flags: unchecked
Name: "assochnt"; Description: "Связать файлы .hnt с приложением"; GroupDescription: "Ассоциации:"

[Files]
; The one-folder PyInstaller output.
Source: "..\dist\HyperNovelTranslator\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{group}\{#MyAppName}"; Filename: "{app}\{#MyAppExeName}"
Name: "{group}\{cm:UninstallProgram,{#MyAppName}}"; Filename: "{uninstallexe}"
Name: "{autodesktop}\{#MyAppName}"; Filename: "{app}\{#MyAppExeName}"; Tasks: desktopicon

[Registry]
; Associate the .hnt project file with the app (per-user, no admin needed).
Root: HKCU; Subkey: "Software\Classes\.hnt"; ValueType: string; ValueName: ""; ValueData: "HyperNovelTranslator.Project"; Flags: uninsdeletevalue; Tasks: assochnt
Root: HKCU; Subkey: "Software\Classes\HyperNovelTranslator.Project"; ValueType: string; ValueName: ""; ValueData: "Книга HyperNovelTranslator"; Flags: uninsdeletekey; Tasks: assochnt
Root: HKCU; Subkey: "Software\Classes\HyperNovelTranslator.Project\DefaultIcon"; ValueType: string; ValueName: ""; ValueData: "{app}\{#MyAppExeName},0"; Tasks: assochnt
Root: HKCU; Subkey: "Software\Classes\HyperNovelTranslator.Project\shell\open\command"; ValueType: string; ValueName: ""; ValueData: """{app}\{#MyAppExeName}"" ""%1"""; Tasks: assochnt

[Run]
Filename: "{app}\{#MyAppExeName}"; Description: "{cm:LaunchProgram,{#MyAppName}}"; Flags: nowait postinstall skipifsilent
