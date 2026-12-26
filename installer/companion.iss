[Setup]
AppId=TalkingForeverAlpha
AppName=Talking Forever Alpha
AppVersion={#ReleaseVersion}
AppPublisher=Trevisoft
AppPublisherURL=https://trevisoft.dev
AppSupportURL=https://github.com/trevonerd/talking-forever
AppUpdatesURL=https://github.com/trevonerd/talking-forever/releases
VersionInfoVersion={#NumericVersion}
VersionInfoDescription=Talking Forever Windows Companion Setup
DefaultDirName={localappdata}\Programs\Talking Forever Alpha
DefaultGroupName=Talking Forever Alpha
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
DestinationDenied=Windows denied access to "%1" (error 5).%n%nChoose a folder where your account can create files and folders. You can use the same drive outside Program Files.
it.DestinationDenied=Windows ha negato l'accesso a "%1" (errore 5).%n%nScegli una cartella in cui puoi creare file e sottocartelle, anche sullo stesso disco fuori da Programmi.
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
Name: "{group}\Talking Forever Alpha"; Filename: "{app}\TalkingForever.exe"; WorkingDir: "{app}"
Name: "{userdesktop}\Talking Forever Alpha"; Filename: "{app}\TalkingForever.exe"; WorkingDir: "{app}"; Tasks: desktopicon

[Registry]
Root: HKCU; Subkey: "Software\Microsoft\Windows\CurrentVersion\Run"; ValueType: string; ValueName: "TalkingForeverAlpha"; ValueData: """{app}\TalkingForever.exe"" --tray"; Check: CompanionStartsWithWindows

[Run]
Filename: "{app}\TalkingForever.exe"; WorkingDir: "{app}"; Description: "{cm:LaunchProgram,Talking Forever}"; Flags: nowait postinstall skipifsilent; Check: CompanionCanLaunch

[Code]
const
  StartupKey = 'Software\Microsoft\Windows\CurrentVersion\Run';
  StartupName = 'TalkingForeverAlpha';
  FileAddFile = 2;
  FileAddSubdirectory = 4;
  ShareReadWriteDelete = 7;
  OpenExisting = 3;
  FileFlagBackupSemantics = $02000000;
  AccessDenied = 5;

function OpenSetupDirectory(Path: String; Access, Share: DWORD;
  Security: NativeInt; Disposition, Flags: DWORD; Template: NativeInt): NativeInt;
  external 'CreateFileW@kernel32.dll stdcall setuponly';

function CloseSetupDirectory(Value: NativeInt): BOOL;
  external 'CloseHandle@kernel32.dll stdcall setuponly';

function DestinationError: String;
var
  Dir, Parent: String;
  Access: DWORD;
  H: NativeInt;
begin
  Result := '';
  Dir := RemoveBackslashUnlessRoot(WizardDirValue);
  Access := FileAddFile or FileAddSubdirectory;
  { Check the first directory Setup must write to without creating anything. }
  while not DirExists(Dir) do begin
    if FileExists(Dir) then
      Exit;
    Parent := ExtractFileDir(Dir);
    if (Parent = '') or (Parent = Dir) then
      Exit;
    Dir := Parent;
    Access := FileAddSubdirectory;
  end;

  H := OpenSetupDirectory(Dir, Access, ShareReadWriteDelete, 0,
    OpenExisting, FileFlagBackupSemantics, 0);
  if H <> -1 then
    CloseSetupDirectory(H)
  else if DLLGetLastError = AccessDenied then begin
    Log('Destination access denied (5): ' + Dir);
    Result := FmtMessage(CustomMessage('DestinationDenied'), [Dir]);
  end;
  { Leave other errors, such as a missing drive, to Setup. }
end;

function NextButtonClick(CurPageID: Integer): Boolean;
var
  Problem: String;
begin
  Result := True;
  if (CurPageID = wpSelectDir) and not WizardSilent then begin
    Problem := DestinationError;
    if Problem <> '' then begin
      MsgBox(Problem, mbError, MB_OK);
      Result := False;
    end;
  end;
end;

function PrepareToInstall(var NeedsRestart: Boolean): String;
begin
  { Also cover silent installs and upgrades that skip the directory page. }
  Result := DestinationError;
end;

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
