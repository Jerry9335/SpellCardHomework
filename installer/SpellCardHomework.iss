; 符卡作业簿 · Inno Setup 7 安装包脚本（英文产物名）
; 先构建 PyInstaller 产物：dist\SpellCardHomework\
; 运行：ISCC.exe installer\SpellCardHomework.iss

#define MyAppName "SpellCardHomework"
#define MyAppDisplayName "符卡作业簿"
#define MyAppVersion "1.2.3"
#define MyAppFileVersion "1.2.3.0"
#define MyAppPublisher "Shinichi, Fastrof & 会哈气の祥"
#define MyAppExeName "SpellCardHomework.exe"
#define MyAppURL "https://github.com/Jerry9335/SpellCardHomework"

[Setup]
AppId={{8F3A9C21-5B7D-4E6A-9C2F-1D4B7E8A6C10}
AppMutex=Local\SpellCardHomework.SingleInstance
CloseApplications=yes
CloseApplicationsFilter=SpellCardHomework.exe
RestartApplications=no
UsePreviousTasks=no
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
DefaultDirName={autopf}\SpellCardHomework
DefaultGroupName={#MyAppDisplayName}
DisableProgramGroupPage=yes
OutputDir=Output
OutputBaseFilename=SpellCardHomework-Setup-{#MyAppVersion}
Compression=lzma2
SolidCompression=yes
WizardStyle=modern
ArchitecturesInstallIn64BitMode=x64compatible
SetupIconFile=..\assets\icon.ico
LicenseFile=EULA.txt
UninstallDisplayIcon={app}\{#MyAppExeName}
PrivilegesRequired=lowest
PrivilegesRequiredOverridesAllowed=dialog

[Languages]
Name: "chinesesimplified"; MessagesFile: "Languages\ChineseSimplified.isl"
Name: "english"; MessagesFile: "compiler:Default.isl"

[Tasks]
Name: "desktopicon"; Description: "{cm:CreateDesktopIcon}"; GroupDescription: "{cm:AdditionalIcons}"; Flags: unchecked
Name: "resetlicense"; Description: "清除本机授权与试用记录（重新激活）"; GroupDescription: "其他任务"; Flags: unchecked

[Files]
Source: "..\dist\SpellCardHomework\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs
Source: "使用说明-1.2.3.md"; DestDir: "{app}"; Flags: ignoreversion

[Icons]
Name: "{group}\{#MyAppDisplayName}"; Filename: "{app}\{#MyAppExeName}"; AppUserModelID: "符卡作业簿"
Name: "{group}\使用说明"; Filename: "{app}\使用说明-1.2.3.md"
Name: "{group}\{cm:UninstallProgram,{#MyAppDisplayName}}"; Filename: "{uninstallexe}"
Name: "{autodesktop}\{#MyAppDisplayName}"; Filename: "{app}\{#MyAppExeName}"; Tasks: desktopicon; AppUserModelID: "符卡作业簿"

[Run]
Filename: "{app}\{#MyAppExeName}"; Description: "{cm:LaunchProgram,{#MyAppDisplayName}}"; Flags: nowait postinstall skipifsilent runasoriginaluser

[Code]
var
  PreviousExeExists: Boolean;
  HadPreviousData: Boolean;
  BackupDir: String;
  RegBackupFile: String;
  DataRestored: Boolean;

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

procedure BackupData;
var
  ResultCode: Integer;
begin
  BackupDir := ExpandConstant('{tmp}\SpellCardHomeworkUpgradeBackup');
  RegBackupFile := BackupDir + '\hkcu.reg';
  ForceDirectories(BackupDir);

  // 旧版卸载器会删这两个目录；备份放在临时目录，不会被它清掉。
  RunRobocopy(ExpandConstant('{userappdata}\SpellCardHomework'),
    BackupDir + '\appdata');
  RunRobocopy(ExpandConstant('{localappdata}\SpellCardHomework'),
    BackupDir + '\localappdata');

  { 旧版卸载器还会删 HKCU 的 trial 记录；一并备份。 }
  if RegKeyExists(HKEY_CURRENT_USER, 'Software\Shinichi\SpellCardHomework') then
    Exec(ExpandConstant('{cmd}'),
      '/C reg.exe export "HKCU\Software\Shinichi\SpellCardHomework" "' +
      RegBackupFile + '" /y >NUL',
      '', SW_HIDE, ewWaitUntilTerminated, ResultCode);
end;

procedure RestoreData;
var
  ResultCode: Integer;
  AllOk: Boolean;
begin
  if DataRestored then
    Exit;
  AllOk := True;

  if DirExists(BackupDir + '\appdata') then
    AllOk := RunRobocopy(BackupDir + '\appdata',
      ExpandConstant('{userappdata}\SpellCardHomework')) and AllOk;
  if DirExists(BackupDir + '\localappdata') then
    AllOk := RunRobocopy(BackupDir + '\localappdata',
      ExpandConstant('{localappdata}\SpellCardHomework')) and AllOk;

  if FileExists(RegBackupFile) then
    AllOk := Exec(ExpandConstant('{cmd}'),
      '/C reg.exe import "' + RegBackupFile + '" >NUL',
      '', SW_HIDE, ewWaitUntilTerminated, ResultCode) and AllOk;
  DataRestored := AllOk;
end;

function InitializeSetup(): Boolean;
begin
  BackupDir := ExpandConstant('{tmp}\SpellCardHomeworkUpgradeBackup');
  RegBackupFile := BackupDir + '\hkcu.reg';
  HadPreviousData := DirExists(ExpandConstant('{userappdata}\SpellCardHomework'))
    or DirExists(ExpandConstant('{localappdata}\SpellCardHomework'));
  DataRestored := False;
  BackupData;
  Result := True;
end;

function PrepareToInstall(var NeedsRestart: Boolean): String;
begin
  { 必须在文件复制前判断：旧目录里已有 exe = 覆盖升级，不能重置引导。 }
  PreviousExeExists := FileExists(ExpandConstant('{app}\{#MyAppExeName}'));
  Result := '';
end;

procedure WriteOnboardingRequest;
var
  DirName, FileName: String;
begin
  DirName := ExpandConstant('{userappdata}\SpellCardHomework');
  ForceDirectories(DirName);
  FileName := DirName + '\onboarding_request.json';
  SaveStringToFile(FileName, '{"reason":"fresh_or_reinstall"}', False);
end;

procedure CurStepChanged(CurStep: TSetupStep);
begin
  if CurStep = ssPostInstall then
  begin
    { 旧版卸载器可能已经清掉数据；安装完成后优先还原。 }
    RestoreData;

    { 旧 exe 不存在才是新装/卸载重装；覆盖升级绝不写这个标记。 }
    if (not PreviousExeExists) and (not HadPreviousData) then
      WriteOnboardingRequest();

    if WizardIsTaskSelected('resetlicense') then
    begin
      DeleteFile(ExpandConstant('{userappdata}\SpellCardHomework\license.json'));
      DeleteFile(ExpandConstant('{userappdata}\SpellCardHomework\trial.json'));
      DeleteFile(ExpandConstant('{localappdata}\SpellCardHomework\.spellcard_trial'));
      RegDeleteKeyIncludingSubkeys(HKEY_CURRENT_USER, 'Software\Shinichi\SpellCardHomework');
    end;
  end;
end;

procedure DeinitializeSetup();
begin
  { 安装取消/失败时也还原，避免旧卸载器删完数据后留下空配置。 }
  RestoreData;
end;

procedure CurUninstallStepChanged(CurUninstallStep: TUninstallStep);
begin
  if CurUninstallStep = usUninstall then
  begin
    // 1.2.3 起默认保留配置、授权、账本与日志。
    // 需要清除时，用安装器的“清除本机授权与试用记录”任务或手动删除。
  end;
end;
