; Setup of the desktop app: everything it needs in one PravaahForge_Setup_<version>.exe - the app packed by
; PyInstaller (dist\PravaahForge) and Microsoft's WebView2 bootstrapper, run only where WebView2 is missing.
; Installed for the user, no admin (%LOCALAPPDATA%\Programs\PravaahForge), Start menu and Desktop shortcuts.
; Its own AppId, folder, config and ports: installed beside the old PravaahForge (SewerWater) without touching it
; (user decision 26-Nov-2026). The data is not here: the app asks for a master folder on its first run (app.py) and
; the uninstaller leaves it alone.
;     build_setup.bat  (PyInstaller, then ISCC installer\PravaahForge.iss)

#define AppName "PravaahForge"
#define AppExe "PravaahForge.exe"
#ifndef AppVersion
  ; build_setup.bat passes launcher\about.py APP_VERSION (/DAppVersion=...); this only when ISCC runs alone
  #define AppVersion "0.1.0"
#endif

[Setup]
AppId={{6D6F7998-67F1-4E8B-88C0-6BECAEA594B8}
AppName={#AppName}
AppVersion={#AppVersion}
AppVerName={#AppName} {#AppVersion}
AppPublisher=Aurobindoji
DefaultDirName={autopf}\PravaahForge
DefaultGroupName={#AppName}
DisableProgramGroupPage=yes
PrivilegesRequired=lowest
PrivilegesRequiredOverridesAllowed=dialog
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
OutputDir=..\dist
OutputBaseFilename=PravaahForge_Setup_{#AppVersion}
Compression=lzma2/max
SolidCompression=yes
WizardStyle=modern
SetupIconFile=PravaahForge.ico
LicenseFile=..\LICENSE
ChangesAssociations=yes
UninstallDisplayIcon={app}\{#AppExe}
UninstallDisplayName={#AppName}
CloseApplications=yes

[Languages]
Name: "english"; MessagesFile: "compiler:Default.isl"

[Tasks]
Name: "desktopicon"; Description: "{cm:CreateDesktopIcon}"; GroupDescription: "{cm:AdditionalIcons}"

[Files]
Source: "..\dist\PravaahForge\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs
Source: "redist\MicrosoftEdgeWebview2Setup.exe"; DestDir: "{tmp}"; Flags: deleteafterinstall; Check: NeedsWebView2

[InstallDelete]
; an older build's files (PyInstaller's _internal changes with every build)
Type: filesandordirs; Name: "{app}\_internal"

[Icons]
Name: "{autoprograms}\{#AppName}"; Filename: "{app}\{#AppExe}"; AppUserModelID: "Aurobindoji.PravaahForge"
Name: "{autodesktop}\{#AppName}"; Filename: "{app}\{#AppExe}"; AppUserModelID: "Aurobindoji.PravaahForge"; Tasks: desktopicon

[Run]
Filename: "{tmp}\MicrosoftEdgeWebview2Setup.exe"; Parameters: "/silent /install"; Check: NeedsWebView2; \
  StatusMsg: "Installing Microsoft Edge WebView2 (internet needed) ..."; Flags: waituntilterminated
Filename: "{app}\{#AppExe}"; Description: "{cm:LaunchProgram,{#AppName}}"; Flags: nowait postinstall skipifsilent
; the app's own update (menu App -> Check for updates, when it is on) runs this setup silently: the app opens again
Filename: "{app}\{#AppExe}"; Flags: nowait postinstall runasoriginaluser; Check: WizardSilent

[Code]
const
  WV2 = '{F3017226-FE2A-4295-8BDF-00C3A9A7E4C5}';   { the WebView2 runtime's id with Edge Update }

function HasWebView2(): Boolean;
var
  v: String;
begin
  Result := (RegQueryStringValue(HKLM, 'SOFTWARE\WOW6432Node\Microsoft\EdgeUpdate\Clients\' + WV2, 'pv', v) and (v <> '') and (v <> '0.0.0.0'))
         or (RegQueryStringValue(HKLM, 'SOFTWARE\Microsoft\EdgeUpdate\Clients\' + WV2, 'pv', v) and (v <> '') and (v <> '0.0.0.0'))
         or (RegQueryStringValue(HKCU, 'Software\Microsoft\EdgeUpdate\Clients\' + WV2, 'pv', v) and (v <> '') and (v <> '0.0.0.0'));
end;

function NeedsWebView2(): Boolean;
begin
  Result := not HasWebView2();
end;
