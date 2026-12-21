#define AppName "ModpackSetup"

[Setup]
AppId={{B3F6D1A4-5C2E-4E8B-9A71-2D4F8C0E6A15}
AppName=Modpack Setup Tool
AppVersion={#AppVersion}
DefaultDirName={localappdata}\Programs\{#AppName}
PrivilegesRequired=lowest
DisableProgramGroupPage=yes
DisableDirPage=yes
OutputDir=..\out
OutputBaseFilename=ModpackSetup-Setup
SetupIconFile=..\app\icon.ico
Compression=lzma2
SolidCompression=yes
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
CloseApplications=yes
UninstallDisplayIcon={app}\ModpackSetup.exe

[Languages]
Name: "ja"; MessagesFile: "compiler:Languages\Japanese.isl"
Name: "en"; MessagesFile: "compiler:Default.isl"

[Tasks]
Name: "desktopicon"; Description: "{cm:CreateDesktopIcon}"

[Files]
Source: "..\dist\ModpackSetup\*"; DestDir: "{app}"; Flags: recursesubdirs ignoreversion

[Icons]
Name: "{autoprograms}\Modpack Setup Tool"; Filename: "{app}\ModpackSetup.exe"
Name: "{autodesktop}\Modpack Setup Tool"; Filename: "{app}\ModpackSetup.exe"; Tasks: desktopicon

[Run]
Filename: "{app}\ModpackSetup.exe"; Description: "{cm:LaunchProgram,Modpack Setup Tool}"; Flags: nowait postinstall
