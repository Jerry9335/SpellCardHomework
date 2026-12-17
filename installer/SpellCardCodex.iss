; 符卡 Codex · Inno Setup 7 安装包脚本
; 先构建：tools\build_codex.ps1
; 再运行：ISCC.exe installer\SpellCardCodex.iss

#define MyAppName "SpellCardCodex"
#define MyAppDisplayName "符卡 Codex"
#define MyAppVersion "2.0.0"
#define MyAppFileVersion "2.0.0.0"
#define MyAppPublisher "Shinichi, Fastrof & 会哈气の祥"
#define MyAppExeName "SpellCardCodex.exe"
#define MyAppURL "https://github.com/Jerry9335/SpellCardHomework"

[Setup]
; 沿用旧作业簿的 AppId，让旧版安装器在升级时按既定方案先备份再替换。
AppId={{8F3A9C21-5B7D-4E6A-9C2F-1D4B7E8A6C10}
AppMutex=Local\SpellCardCodex.SingleInstance
CloseApplications=yes
CloseApplicationsFilter=SpellCardCodex.exe,SpellCardHomework.exe,SpellCardLexicon.exe
RestartApplications=no
UsePreviousTasks=no
UsePreviousAppDir=yes
AppName={#MyAppDisplayName}
AppVersion={#MyAppVersion}
AppVerName={#MyAppDisplayName} {#MyAppVersion}
VersionInfoVersion={#MyAppFileVersion}
VersionInfoProductVersion={#MyAppFileVersion}
VersionInfoProductName={#MyAppDisplayName}
VersionInfoCompany={#MyAppPublisher}
VersionInfoDescription={#MyAppDisplayName} 安装程序
VersionInfoCopyright=Copyright (C) 2025-2026 Shinichi, Fastrof, 会哈气の祥
AppPublisher={#MyAppPublisher}
AppPublisherURL={#MyAppURL}
AppSupportURL={#MyAppURL}
AppUpdatesURL={#MyAppURL}
DefaultDirName={code:GetDefaultCodexDir}
DefaultGroupName={#MyAppDisplayName}
DisableProgramGroupPage=yes
OutputDir=Output
OutputBaseFilename=SpellCardCodex-Setup-{#MyAppVersion}
Compression=lzma2
SolidCompression=yes
WizardStyle=modern
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
SetupIconFile=..\assets\codex\icon.ico
LicenseFile=EULA.txt
UninstallDisplayIcon={app}\{#MyAppExeName}
PrivilegesRequired=lowest
PrivilegesRequiredOverridesAllowed=dialog

[Languages]
Name: "chinesesimplified"; MessagesFile: "compiler:Languages\ChineseSimplified.isl"
Name: "english"; MessagesFile: "compiler:Default.isl"

[Tasks]
Name: "desktopicon"; Description: "{cm:CreateDesktopIcon}"; GroupDescription: "{cm:AdditionalIcons}"; Flags: unchecked

[Files]
Source: "..\dist\SpellCardCodex\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs
Source: "..\README.md"; DestDir: "{app}"; Flags: ignoreversion
Source: "..\LICENSE"; DestDir: "{app}"; Flags: ignoreversion

[Icons]
Name: "{group}\{#MyAppDisplayName}"; Filename: "{app}\{#MyAppExeName}"; AppUserModelID: "Shinichi.SpellCardCodex"
Name: "{group}\{cm:UninstallProgram,{#MyAppDisplayName}}"; Filename: "{uninstallexe}"
Name: "{autodesktop}\{#MyAppDisplayName}"; Filename: "{app}\{#MyAppExeName}"; Check: ShouldCreateDesktopShortcut; AppUserModelID: "Shinichi.SpellCardCodex"

[Run]
Filename: "{app}\{#MyAppExeName}"; Description: "{cm:LaunchProgram,{#MyAppDisplayName}}"; Flags: nowait postinstall skipifsilent runasoriginaluser

[Code]
var
  BackupDir: String;
  RegBackupFile: String;
  DataRestored: Boolean;
  HadHomeworkRun: Boolean;
  HomeworkRunCmd: String;
  LegacyInstallFound: Boolean;
  LegacyInstallDir: String;
  LegacyDesktopFound: Boolean;
  ExistingCodexDesktop: Boolean;
  DetectionDone: Boolean;

const
  RunKey = 'Software\Microsoft\Windows\CurrentVersion\Run';
  UninstallKey = 'Software\Microsoft\Windows\CurrentVersion\Uninstall\{8F3A9C21-5B7D-4E6A-9C2F-1D4B7E8A6C10}_is1';
  UninstallKey32 = 'Software\WOW6432Node\Microsoft\Windows\CurrentVersion\Uninstall\{8F3A9C21-5B7D-4E6A-9C2F-1D4B7E8A6C10}_is1';

function TrimTrailingSlash(Value: String): String;
begin
  Result := Value;
  while (Length(Result) > 3) and (Result[Length(Result)] = '\') do
    Delete(Result, Length(Result), 1);
end;

function IsLegacyInstallDir(Dir: String): Boolean;
begin
  Result := (Dir <> '') and
    FileExists(TrimTrailingSlash(Dir) + '\SpellCardHomework.exe');
end;

procedure DetectLegacyInstall;
var
  Dir: String;
begin
  if DetectionDone then
    Exit;
  DetectionDone := True;
  LegacyInstallFound := False;
  LegacyInstallDir := '';

  // 先读旧作业簿卸载登记（同 AppId 的旧安装），确认目录里确实是旧 exe，
  // 避免把已经升级过的符卡 Codex 自己的登记误认成旧作业簿。
  if RegQueryStringValue(HKEY_CURRENT_USER, UninstallKey,
      'InstallLocation', Dir) and IsLegacyInstallDir(Dir) then
  begin
    LegacyInstallFound := True;
    LegacyInstallDir := TrimTrailingSlash(Dir);
    Exit;
  end;
  if RegQueryStringValue(HKEY_LOCAL_MACHINE, UninstallKey,
      'InstallLocation', Dir) and IsLegacyInstallDir(Dir) then
  begin
    LegacyInstallFound := True;
    LegacyInstallDir := TrimTrailingSlash(Dir);
    Exit;
  end;
  if RegQueryStringValue(HKEY_LOCAL_MACHINE, UninstallKey32,
      'InstallLocation', Dir) and IsLegacyInstallDir(Dir) then
  begin
    LegacyInstallFound := True;
    LegacyInstallDir := TrimTrailingSlash(Dir);
    Exit;
  end;

  // 兜底：部分旧安装没有 InstallLocation，按常见安装位置找旧 exe。
  Dir := ExpandConstant('{autopf}\SpellCardHomework');
  if IsLegacyInstallDir(Dir) then
  begin
    LegacyInstallFound := True;
    LegacyInstallDir := TrimTrailingSlash(Dir);
    Exit;
  end;
  Dir := ExpandConstant('{localappdata}\Programs\SpellCardHomework');
  if IsLegacyInstallDir(Dir) then
  begin
    LegacyInstallFound := True;
    LegacyInstallDir := TrimTrailingSlash(Dir);
  end;
end;

function GetDefaultCodexDir(Param: String): String;
begin
  DetectLegacyInstall;
  if LegacyInstallFound and (LegacyInstallDir <> '') then
    Result := LegacyInstallDir
  else
    Result := ExpandConstant('{autopf}\SpellCardCodex');
end;

function ShouldCreateDesktopShortcut: Boolean;
begin
  // 旧作业簿桌面图标存在时自动替换为符卡 Codex（即使静默安装 / 未勾选任务）；
  // 旧 Codex 桌面图标也保留；全新安装仍由桌面图标任务决定。
  Result := WizardIsTaskSelected('desktopicon') or LegacyDesktopFound or ExistingCodexDesktop;
end;

function IsProcessRunning(const ImageName: String): Boolean;
var
  ResultCode: Integer;
begin
  Result := False;
  if not Exec(ExpandConstant('{cmd}'),
      '/C tasklist /FI "IMAGENAME eq ' + ImageName + '" /NH | find /I "' +
      ImageName + '" >NUL',
      '', SW_HIDE, ewWaitUntilTerminated, ResultCode) then
    Exit;
  Result := ResultCode = 0;
end;

function RunningApplicationList: String;
begin
  Result := '';
  if IsProcessRunning('SpellCardHomework.exe') then
    Result := Result + '  · 符卡作业簿（SpellCardHomework.exe）' + #13#10;
  if IsProcessRunning('SpellCardCodex.exe') then
    Result := Result + '  · 符卡 Codex（SpellCardCodex.exe）' + #13#10;
  if IsProcessRunning('SpellCardLexicon.exe') then
    Result := Result + '  · 符卡单词簿，或它的后台提醒 worker（SpellCardLexicon.exe）' + #13#10;
end;

function EnsureAppsClosed(): Boolean;
var
  Running: String;
  Prompt: String;
begin
  while True do
  begin
    Running := RunningApplicationList;
    if Running = '' then
    begin
      Result := True;
      Exit;
    end;
    if WizardSilent then
    begin
      // 静默更新（/VERYSILENT）无法询问用户：直接返回失败，不覆盖正在运行的程序。
      Log('安装已阻止：以下程序仍在运行：' + #13#10 + Running);
      Result := False;
      Exit;
    end;
    Prompt := '检测到以下程序仍在运行：' + #13#10 + Running + #13#10 +
      '请先将它们完全退出，再点「重试」继续安装。' + #13#10 + #13#10 +
      '退出方法：右键屏幕右下角托盘（或小窗 / 悬浮窗）里的对应图标 →「退出」。' + #13#10 +
      '注意：只关闭窗口或最小化，通常只是缩回托盘，程序仍在运行。' + #13#10 + #13#10 +
      '如果选「取消」，安装会结束，不会修改任何数据。';
    if MsgBox(Prompt, mbError, MB_RETRYCANCEL) = IDCANCEL then
    begin
      Result := False;
      Exit;
    end;
  end;
end;

function RunRobocopy(Source, Dest: String): Boolean;
var
  ResultCode: Integer;
begin
  Result := True;
  if not DirExists(Source) then
    Exit;
  ForceDirectories(Dest);
  if not Exec(ExpandConstant('{cmd}'),
    '/C robocopy "' + Source + '" "' + Dest + '" /E /COPY:DAT /R:1 /W:1 /NFL /NDL /NJH /NJS /NP >NUL',
    '', SW_HIDE, ewWaitUntilTerminated, ResultCode) then
    Result := False
  else
    Result := ResultCode < 8;
end;

function BackupDirExists(SubDir: String): Boolean;
begin
  Result := DirExists(BackupDir + '\' + SubDir);
end;

function BackupData: Boolean;
var
  ResultCode: Integer;
begin
  Result := True;
  BackupDir := ExpandConstant('{tmp}\SpellCardCodexInstallBackup');
  RegBackupFile := BackupDir + '\hkcu-homework.reg';
  ForceDirectories(BackupDir);

  // 旧作业簿卸载器会删这些目录；先备份在 {tmp}，安装/取消后还原。
  Result := RunRobocopy(ExpandConstant('{userappdata}\SpellCardHomework'),
    BackupDir + '\appdata_homework') and Result;
  Result := RunRobocopy(ExpandConstant('{localappdata}\SpellCardHomework'),
    BackupDir + '\localappdata_homework') and Result;
  Result := RunRobocopy(ExpandConstant('{userappdata}\SpellCardLexicon'),
    BackupDir + '\appdata_lexicon') and Result;
  Result := RunRobocopy(ExpandConstant('{userappdata}\SpellCardCodex'),
    BackupDir + '\appdata_codex') and Result;
  Result := RunRobocopy(ExpandConstant('{localappdata}\SpellCardCodex'),
    BackupDir + '\localappdata_codex') and Result;

  if RegKeyExists(HKEY_CURRENT_USER, 'Software\Shinichi\SpellCardHomework') then
  begin
    if not Exec(ExpandConstant('{cmd}'),
        '/C reg.exe export "HKCU\Software\Shinichi\SpellCardHomework" "' +
        RegBackupFile + '" /y >NUL',
        '', SW_HIDE, ewWaitUntilTerminated, ResultCode) then
      Result := False
    else if ResultCode <> 0 then
      Result := False;
  end;
end;

procedure RestoreData;
var
  ResultCode: Integer;
  AllOk: Boolean;
begin
  if DataRestored then
    Exit;
  AllOk := True;

  if BackupDirExists('appdata_homework') then
    AllOk := RunRobocopy(BackupDir + '\appdata_homework',
      ExpandConstant('{userappdata}\SpellCardHomework')) and AllOk;
  if BackupDirExists('localappdata_homework') then
    AllOk := RunRobocopy(BackupDir + '\localappdata_homework',
      ExpandConstant('{localappdata}\SpellCardHomework')) and AllOk;
  if BackupDirExists('appdata_lexicon') then
    AllOk := RunRobocopy(BackupDir + '\appdata_lexicon',
      ExpandConstant('{userappdata}\SpellCardLexicon')) and AllOk;
  if BackupDirExists('appdata_codex') then
    AllOk := RunRobocopy(BackupDir + '\appdata_codex',
      ExpandConstant('{userappdata}\SpellCardCodex')) and AllOk;
  if BackupDirExists('localappdata_codex') then
    AllOk := RunRobocopy(BackupDir + '\localappdata_codex',
      ExpandConstant('{localappdata}\SpellCardCodex')) and AllOk;

  if FileExists(RegBackupFile) then
    AllOk := Exec(ExpandConstant('{cmd}'),
      '/C reg.exe import "' + RegBackupFile + '" >NUL',
      '', SW_HIDE, ewWaitUntilTerminated, ResultCode) and AllOk;
  DataRestored := AllOk;
end;

procedure MigrateLegacyRun;
var
  NewCmd, CheckCmd, ExistingCmd: String;
  HadExistingCodexRun: Boolean;
begin
  HadExistingCodexRun := RegQueryStringValue(HKEY_CURRENT_USER, RunKey,
    'SpellCardCodex', ExistingCmd);
  // 旧作业簿迁移，或已有 Codex 登录项（例如用户先运行过测试版）更新为安装位置。
  if not (HadHomeworkRun or HadExistingCodexRun) then
    Exit;
  NewCmd := '"' + ExpandConstant('{app}\{#MyAppExeName}') + '" --autostart';
  if RegWriteStringValue(HKEY_CURRENT_USER, RunKey, 'SpellCardCodex', NewCmd) then
  begin
    if RegQueryStringValue(HKEY_CURRENT_USER, RunKey, 'SpellCardCodex', CheckCmd)
        and (CheckCmd = NewCmd) then
      RegDeleteValue(HKEY_CURRENT_USER, RunKey, 'SpellCardHomework');
  end;
end;

procedure WriteInstallMarker;
var
  DirName, FileName: String;
begin
  DirName := ExpandConstant('{localappdata}\SpellCardCodex');
  ForceDirectories(DirName);
  FileName := DirName + '\install.marker';
  SaveStringToFile(FileName,
    '{"schema":1,"version":"2.0.0","install_dir":"","installed_at":0,"source":"installer"}', False);
end;

procedure RemoveLegacyShortcuts;
begin
  // 旧版作业簿的快捷方式由旧卸载器移除；这里再兜底清理一次残留，
  // 包括开始菜单里旧名称的分组。新符卡 Codex 的图标已在本步之前创建。
  if LegacyDesktopFound then
  begin
    DeleteFile(ExpandConstant('{userdesktop}\符卡作业簿.lnk'));
    DeleteFile(ExpandConstant('{commondesktop}\符卡作业簿.lnk'));
  end;
  if LegacyInstallFound then
  begin
    DeleteFile(ExpandConstant('{userprograms}\符卡作业簿.lnk'));
    DeleteFile(ExpandConstant('{commonprograms}\符卡作业簿.lnk'));
    DelTree(ExpandConstant('{userprograms}\符卡作业簿'), True, True, True);
    DelTree(ExpandConstant('{commonprograms}\符卡作业簿'), True, True, True);
  end;
end;

procedure RemoveRunEntries;
begin
  RegDeleteValue(HKEY_CURRENT_USER, RunKey, 'SpellCardCodex');
  RegDeleteValue(HKEY_CURRENT_USER, RunKey, 'SpellCardHomework');
end;

procedure RemoveUserData;
begin
  DelTree(ExpandConstant('{userappdata}\SpellCardHomework'), True, True, True);
  DelTree(ExpandConstant('{localappdata}\SpellCardHomework'), True, True, True);
  DelTree(ExpandConstant('{userappdata}\SpellCardLexicon'), True, True, True);
  DelTree(ExpandConstant('{userappdata}\SpellCardCodex'), True, True, True);
  DelTree(ExpandConstant('{localappdata}\SpellCardCodex'), True, True, True);
  RegDeleteKeyIncludingSubkeys(HKEY_CURRENT_USER, 'Software\Shinichi\SpellCardHomework');
end;

function InitializeSetup(): Boolean;
begin
  Result := EnsureAppsClosed;
  if not Result then
    Exit;
  Result := True;
  BackupDir := ExpandConstant('{tmp}\SpellCardCodexInstallBackup');
  RegBackupFile := BackupDir + '\hkcu-homework.reg';
  DataRestored := False;
  DetectionDone := False;
  LegacyDesktopFound :=
    FileExists(ExpandConstant('{userdesktop}\符卡作业簿.lnk')) or
    FileExists(ExpandConstant('{commondesktop}\符卡作业簿.lnk'));
  ExistingCodexDesktop :=
    FileExists(ExpandConstant('{userdesktop}\符卡 Codex.lnk')) or
    FileExists(ExpandConstant('{commondesktop}\符卡 Codex.lnk'));
  DetectLegacyInstall;
  HadHomeworkRun := RegQueryStringValue(HKEY_CURRENT_USER, RunKey,
    'SpellCardHomework', HomeworkRunCmd);
  if not BackupData then
  begin
    MsgBox('无法完整备份旧的符卡作业簿 / 单词簿 / Codex 用户数据，安装已取消。' + #13#10 +
      '请先完全退出符卡作业簿、符卡单词簿与符卡 Codex，并确认磁盘可以写入后重试。' + #13#10 +
      '现有配置、API Key、授权与试用记录均未删除。',
      mbCriticalError, MB_OK);
    Result := False;
  end;
end;

function PrepareToInstall(var NeedsRestart: Boolean): String;
begin
  NeedsRestart := False;
  if not EnsureAppsClosed then
    Result := '安装已取消：检测到符卡作业簿 / 符卡单词簿 / 符卡 Codex 仍在运行。' +
      '请先完全退出它们，再重新运行安装程序。'
  else
    Result := '';
end;

procedure InitializeWizard();
var
  Info: String;
begin
  if LegacyInstallFound then
  begin
    Info := '已检测到旧版符卡作业簿：' + LegacyInstallDir + #13#10 +
      '升级会保留设置、API Key、授权与试用记录，并把桌面和开始菜单的旧快捷方式替换为符卡 Codex。';
    WizardForm.WelcomeLabel2.Caption := Info;
  end;
end;

procedure CurStepChanged(CurStep: TSetupStep);
begin
  if CurStep = ssPostInstall then
  begin
    RestoreData;
    MigrateLegacyRun;
    WriteInstallMarker;
    RemoveLegacyShortcuts;
  end;
end;

procedure DeinitializeSetup();
begin
  { 安装取消/失败时也还原，避免旧卸载器删完数据后留下空配置。 }
  RestoreData;
end;

function InitializeUninstall(): Boolean;
begin
  RemoveRunEntries;
  if SuppressibleMsgBox(
      '是否同时清除符卡 Codex、符卡作业簿与符卡单词簿的用户数据？' + #13#10 +
      '将删除两册书的配置、授权/试用记录、学习进度、提醒状态，以及 Codex 设置。' + #13#10 +
      '默认不删除；选择“否”会保留全部用户数据。',
      mbConfirmation, MB_YESNO, IDNO) = IDYES then
    RemoveUserData;
  Result := True;
end;
