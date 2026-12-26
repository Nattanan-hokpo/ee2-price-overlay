; Inno Setup 6: iscc /DAppVersion=1.0.0 tools\installer.iss   -> dist\EE2-Price-Overlay-Setup-1.0.0.exe
; Installs for the current user only, needs no administrator.
#ifndef AppVersion
  #error pass /DAppVersion=x.y.z
#endif
#define AppName "EE2 Price Overlay"
#define Exe "EE2 Price Overlay.exe"

[Setup]
AppId={{7C1C2B6E-6E0B-4B62-9C0B-5B6D1E2A9F47}
AppName={#AppName}
AppVersion={#AppVersion}
AppVerName={#AppName} {#AppVersion}
AppPublisher=EE2 Price Overlay (fan project)
VersionInfoVersion={#AppVersion}
DefaultDirName={localappdata}\Programs\{#AppName}
DisableProgramGroupPage=yes
DisableWelcomePage=no
PrivilegesRequired=lowest
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
MinVersion=10.0.17763
OutputDir=..\dist
OutputBaseFilename=EE2-Price-Overlay-Setup-{#AppVersion}
SetupIconFile=..\app\overlay.ico
UninstallDisplayIcon={app}\{#Exe}
Compression=lzma2/max
SolidCompression=yes
WizardStyle=modern
ShowLanguageDialog=auto
CloseApplications=no

[Languages]
Name: "en"; MessagesFile: "compiler:Default.isl"
Name: "th"; MessagesFile: "compiler:Default.isl,Thai.isl"

[CustomMessages]
en.Autostart=Start together with Windows
th.Autostart=เปิดพร้อม Windows
en.Group=Icons and start:
th.Group=ไอคอนและการเปิด:
en.Guide=Guide
th.Guide=คู่มือ
en.StillRunning=EE2 Price Overlay is still running. Quit it from the icon next to the clock, then try again.
th.StillRunning=EE2 Price Overlay ยังเปิดอยู่ คลิกขวาที่ไอคอนข้างนาฬิกาแล้วเลือกออกจากโปรแกรม จากนั้นลองใหม่อีกครั้ง
en.InUse=Another program is using files of EE2 Price Overlay. Close it, then try again.
th.InUse=มีโปรแกรมอื่นเปิดไฟล์ของ EE2 Price Overlay อยู่ ปิดโปรแกรมนั้นแล้วลองใหม่อีกครั้ง
en.DeleteData=Also delete your settings and the remembered stash values?
th.DeleteData=ลบการตั้งค่าและมูลค่าคลังที่จำไว้ด้วยไหม

[Tasks]
Name: "desktopicon"; Description: "{cm:CreateDesktopIcon}"; GroupDescription: "{cm:Group}"
Name: "autostart"; Description: "{cm:Autostart}"; GroupDescription: "{cm:Group}"; Flags: unchecked

[Files]
Source: "..\dist\{#AppName}\{#Exe}"; DestDir: "{app}"; Flags: ignoreversion
Source: "..\dist\{#AppName}\_internal\*"; DestDir: "{app}\_internal"; Flags: ignoreversion recursesubdirs createallsubdirs
Source: "..\README.txt"; DestDir: "{app}"; Flags: ignoreversion

[Icons]
Name: "{autoprograms}\{#AppName}"; Filename: "{app}\{#Exe}"
Name: "{autodesktop}\{#AppName}"; Filename: "{app}\{#Exe}"; Tasks: desktopicon

[Registry]
Root: HKCU; Subkey: "Software\Microsoft\Windows\CurrentVersion\Run"; ValueType: string; ValueName: "{#AppName}"; ValueData: """{app}\{#Exe}"""; Tasks: autostart

[Run]
Filename: "{app}\{#Exe}"; Description: "{cm:LaunchProgram,{#AppName}}"; Flags: nowait postinstall skipifsilent

[UninstallDelete]
Type: filesandordirs; Name: "{app}\data\update"
Type: filesandordirs; Name: "{app}\data\icons"
Type: filesandordirs; Name: "{app}\data\icons_unique"
Type: filesandordirs; Name: "{app}\data\icons_decoy"
Type: files; Name: "{app}\data\prices_*.json"
Type: files; Name: "{app}\data\words.npz"
Type: files; Name: "{app}\data\rows.npz"
Type: files; Name: "{app}\data\names.json"
Type: filesandordirs; Name: "{app}\logs"
Type: dirifempty; Name: "{app}\data"
Type: dirifempty; Name: "{app}"

[Code]
var
  Begun, Done: Boolean;

{ The old files stay beside the new ones until all of these are there. A virus scanner may hold one of them for a moment. }
function SetAside(Name: String): Boolean;
var I: Integer;
begin
  Result := not (FileExists(Name) or DirExists(Name));
  if not Result then begin
    DelTree(Name + '.old', True, True, True);
    for I := 1 to 20 do begin
      Result := RenameFile(Name, Name + '.old');
      if Result then Break;
      Sleep(250);
    end;
  end;
end;

procedure PutBack(Name: String);
begin
  if FileExists(Name + '.old') or DirExists(Name + '.old') then begin
    DelTree(Name, True, True, True);
    RenameFile(Name + '.old', Name);
  end;
end;

procedure PutAllBack();
begin
  PutBack(ExpandConstant('{app}\{#Exe}'));
  PutBack(ExpandConstant('{app}\_internal'));
end;

procedure CurStepChanged(Step: TSetupStep);
begin
  if Step = ssPostInstall then begin
    Done := True;
    DelTree(ExpandConstant('{app}\{#Exe}.old'), False, True, False);
    DelTree(ExpandConstant('{app}\_internal.old'), True, True, True);
  end;
end;

procedure DeinitializeSetup();
var R: Integer;
begin
  try
    if Begun and not Done then PutAllBack();
    { started by the program itself to bring it up to date: open it again, also when that has failed }
    if (ExpandConstant('{param:RELAUNCH|0}') = '1') and not CheckForMutexes('EE2-PriceOverlay') then
      Exec(ExpandConstant('{app}\{#Exe}'), '', '', SW_SHOWNORMAL, ewNoWait, R);
  except
    Log(GetExceptionMessage);
  end;
end;

function CloseRunning(): Boolean;
var R: Integer;
begin
  Result := True;
  if CheckForMutexes('EE2-PriceOverlay') then begin
    if FileExists(ExpandConstant('{app}\{#Exe}')) then
      Exec(ExpandConstant('{app}\{#Exe}'), '--quit', '', SW_HIDE, ewWaitUntilTerminated, R);
    Result := not CheckForMutexes('EE2-PriceOverlay');
  end;
end;

function PrepareToInstall(var NeedsRestart: Boolean): String;
begin
  Result := '';
  if not CloseRunning() then Result := CustomMessage('StillRunning')
  else if SetAside(ExpandConstant('{app}\{#Exe}')) and SetAside(ExpandConstant('{app}\_internal')) then Begun := True
  else begin
    PutAllBack();
    Result := CustomMessage('InUse');
  end;
end;

function InitializeUninstall(): Boolean;
begin
  Result := CloseRunning();
  if not Result then SuppressibleMsgBox(CustomMessage('StillRunning'), mbError, MB_OK, IDOK);
end;

procedure CurUninstallStepChanged(Step: TUninstallStep);
begin
  if Step = usUninstall then begin
    RegDeleteValue(HKCU, 'Software\Microsoft\Windows\CurrentVersion\Run', '{#AppName}');
    if SuppressibleMsgBox(CustomMessage('DeleteData'), mbConfirmation, MB_YESNO or MB_DEFBUTTON2, IDNO) = IDYES then begin
      DelTree(ExpandConstant('{app}\data'), True, True, True);
      DelTree(ExpandConstant('{app}\exports'), True, True, True);
      DeleteFile(ExpandConstant('{app}\config.json'));
    end;
  end;
end;
