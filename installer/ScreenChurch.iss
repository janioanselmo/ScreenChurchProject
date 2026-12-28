; To test the installer without touching the installed program, compile a copy
; with another identity: ISCC /DMyAppName=ScreenChurchTeste /DMyAppId=ScreenChurchTeste /O<folder>
#ifndef MyAppName
  #define MyAppName "ScreenChurch"
#endif
#ifndef MyAppId
  #define MyAppId "{{6F56E12E-9913-4ED4-9146-DF771C06F393}"
#endif
; The VERSION file is the only place with the number.
#define VersionFile FileOpen(AddBackslash(SourcePath) + "..\VERSION")
#define MyAppVersion Trim(FileRead(VersionFile))
#expr FileClose(VersionFile)
#define MyAppPublisher "Jânio Anselmo, Eng. Me"
#define MyAppURL "https://github.com/janioanselmo/ScreenChurchProject"
#define MyAppExeName "ScreenChurch.exe"

[Setup]
AppId={#MyAppId}
AppName={#MyAppName}
AppVersion={#MyAppVersion}
VersionInfoVersion={#MyAppVersion}
LicenseFile=..\licenses\GPL-3.0.txt
AppPublisher={#MyAppPublisher}
AppPublisherURL={#MyAppURL}
AppSupportURL={#MyAppURL}
AppUpdatesURL={#MyAppURL}
DefaultDirName={localappdata}\Programs\{#MyAppName}
DefaultGroupName={#MyAppName}
DisableProgramGroupPage=yes
OutputDir=Output
OutputBaseFilename={#MyAppName}_Setup_v{#MyAppVersion}
Compression=lzma2
SolidCompression=yes
WizardStyle=modern
PrivilegesRequired=lowest
ArchitecturesAllowed=x64os
UninstallDisplayIcon={app}\{#MyAppExeName}
SetupLogging=yes

[Languages]
Name: "brazilianportuguese"; MessagesFile: "compiler:Languages\BrazilianPortuguese.isl"
Name: "english"; MessagesFile: "compiler:Default.isl"

[Tasks]
Name: "desktopicon"; Description: "Criar atalho na Área de Trabalho"; GroupDescription: "Atalhos:"; Flags: unchecked

[InstallDelete]
; Qt libraries of an older version that this one no longer uses.
Type: filesandordirs; Name: "{app}\_internal\PyQt5"

[Files]
Source: "..\dist\ScreenChurch\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

; The program creates ScreenChurchData itself. {userdocs} may be another folder
; (OneDrive), which left an empty copy there.

[Icons]
Name: "{autoprograms}\{#MyAppName}"; Filename: "{app}\{#MyAppExeName}"; WorkingDir: "{app}"
Name: "{autodesktop}\{#MyAppName}"; Filename: "{app}\{#MyAppExeName}"; WorkingDir: "{app}"; Tasks: desktopicon

[Run]
Filename: "{app}\{#MyAppExeName}"; Description: "Abrir o ScreenChurch"; Flags: nowait postinstall skipifsilent

[Code]
function VlcInstalled(): Boolean;
begin
  Result := RegKeyExists(HKLM64, 'SOFTWARE\VideoLAN\VLC')
    or RegKeyExists(HKLM32, 'SOFTWARE\VideoLAN\VLC')
    or RegKeyExists(HKCU, 'SOFTWARE\VideoLAN\VLC');
end;

function InitializeSetup(): Boolean;
begin
  Result := True;
  if not VlcInstalled() then begin
    MsgBox(
      'Atenção: o VLC Media Player 64-bit não foi encontrado.' + #13#10 + #13#10 +
      'O ScreenChurch usa o VLC para reproduzir vídeos. Instale o VLC 64-bit nesta máquina para garantir a reprodução de MP4, MOV, MKV, AVI, WMV e FLV.',
      mbInformation,
      MB_OK
    );
  end;
end;
