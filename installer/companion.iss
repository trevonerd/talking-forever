[Setup]
AppId={{E596A301-6BDA-4CB0-A81E-A0C45B63089A}
AppName=Talking Forever
AppVersion={#ReleaseVersion}
AppPublisher=Trevisoft
AppPublisherURL=https://trevisoft.dev
AppSupportURL=https://github.com/trevonerd/talking-forever
AppUpdatesURL=https://github.com/trevonerd/talking-forever/releases
VersionInfoVersion={#ReleaseVersion}
VersionInfoDescription=Talking Forever Windows Companion Setup
DefaultDirName={localappdata}\Programs\Talking Forever
DefaultGroupName=Talking Forever
DisableProgramGroupPage=yes
DisableStartupPrompt=yes
DisableWelcomePage=no
LanguageDetectionMethod=none
ShowLanguageDialog=yes
UsePreviousLanguage=no
PrivilegesRequired=lowest
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
RestartApplications=no
UninstallDisplayIcon={app}\TalkingForever.exe
SetupIconFile=..\companion\microphone.ico
OutputBaseFilename=TalkingForever-{#ReleaseVersion}-setup-windows-x64
Compression=lzma2/fast
SolidCompression=yes
WizardStyle=modern dark hidebevels
WizardBackColor=#101b1e
WizardImageBackColor=#101b1e
WizardSmallImageBackColor=#101b1e
WizardImageFile={#Artwork}\welcome.bmp
WizardSmallImageFile={#Artwork}\shield.bmp

[Languages]
Name: en; MessagesFile: "compiler:Default.isl"
Name: it; MessagesFile: "compiler:Languages\Italian.isl"

[Messages]
en.WelcomeLabel2=Install the Windows companion for World of Warcraft: Forever.%n%nYou can download the default speech model (60 MB) during setup. The companion downloads other models when you select them. Speech and translation then run locally.
it.WelcomeLabel2=Installa il Companion Windows per World of Warcraft: Forever.%n%nPuoi scaricare il modello vocale di base (60 MB) durante l'installazione. Il Companion scarica gli altri modelli quando li scegli. Poi elabora voce e traduzioni sul PC.
en.FinishedLabel=Open Talking Forever to test your microphone. Install the WoW addon separately.
it.FinishedLabel=Apri Talking Forever per provare il microfono. Installa separatamente l'addon di WoW.

[CustomMessages]
en.DownloadBase=Download the Balanced speech model (60 MB, requires internet)
it.DownloadBase=Scarica il modello vocale Balanced (60 MB, richiede Internet)
en.CompanionOpen=Talking Forever is still running. When you're ready to switch, select Exit from its notification icon, then open the installed copy from Start.
it.CompanionOpen=Talking Forever risulta ancora aperto. Per passare alla copia installata, scegli Esci dall'icona nell'area di notifica e poi apri Talking Forever dal menu Start.

[Tasks]
Name: desktopicon; Description: "{cm:CreateDesktopIcon}"; Flags: unchecked
Name: basemodel; Description: "{cm:DownloadBase}"; Flags: checkedonce

[Files]
Source: "{#Payload}\*"; DestDir: "{app}"; Excludes: "\models\*"; Flags: ignoreversion recursesubdirs
Source: "{#BaseUrl}"; DestDir: "{app}\models"; DestName: "{#BaseName}"; ExternalSize: {#BaseSize}; Hash: "{#BaseHash}"; Flags: external download ignoreversion; Tasks: basemodel; Check: NeedsBaseModel

[Icons]
Name: "{group}\Talking Forever"; Filename: "{app}\TalkingForever.exe"; WorkingDir: "{app}"
Name: "{userdesktop}\Talking Forever"; Filename: "{app}\TalkingForever.exe"; WorkingDir: "{app}"; Tasks: desktopicon

[Registry]
Root: HKCU; Subkey: "Software\Microsoft\Windows\CurrentVersion\Run"; ValueType: string; ValueName: "TalkingForever"; ValueData: """{app}\TalkingForever.exe"" --tray"; Check: CompanionStartsWithWindows

[Run]
Filename: "{app}\TalkingForever.exe"; WorkingDir: "{app}"; Description: "{cm:LaunchProgram,Talking Forever}"; Flags: nowait postinstall skipifsilent; Check: CompanionCanLaunch

[Code]
const
  StartupKey = 'Software\Microsoft\Windows\CurrentVersion\Run';
  StartupName = 'TalkingForever';

function HasBaseModel(FileName: String): Boolean;
begin
  Result := False;
  if FileExists(FileName) then
    try
      Result := CompareText(GetSHA256OfFile(FileName), '{#BaseHash}') = 0;
    except
      Log('Unable to verify existing speech model: ' + FileName);
    end;
end;

function NeedsBaseModel: Boolean;
var
  CacheRoot: String;
begin
  CacheRoot := GetEnv('LOCALAPPDATA');
  if CacheRoot = '' then
    CacheRoot := ExpandConstant('{localappdata}');
  Result := not HasBaseModel(ExpandConstant('{app}\models\{#BaseName}')) and
            not HasBaseModel(AddBackslash(CacheRoot) + 'TalkingForever\models\{#BaseName}');
end;

function CompanionCanLaunch: Boolean;
begin
  Result := not CheckForMutexes('Local\TalkingForeverCompanion_v1');
end;

procedure CurPageChanged(CurPageID: Integer);
begin
  if (CurPageID = wpFinished) and not CompanionCanLaunch then
    WizardForm.FinishedLabel.Caption := CustomMessage('CompanionOpen');
end;

function CompanionStartsWithWindows: Boolean;
var
  Command: String;
begin
  Result := RegQueryStringValue(HKCU, StartupKey, StartupName, Command) and (Command <> '');
end;

procedure CurUninstallStepChanged(CurUninstallStep: TUninstallStep);
var
  Command: String;
begin
  if (CurUninstallStep = usPostUninstall) and
    RegQueryStringValue(HKCU, StartupKey, StartupName, Command) and
    (CompareText(Command, ExpandConstant('"{app}\TalkingForever.exe" --tray')) = 0) then
    RegDeleteValue(HKCU, StartupKey, StartupName);
end;
