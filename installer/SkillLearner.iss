; SkillLearner Windows 설치 파일 (Inno Setup 6)
; 빌드: ISCC.exe /DAppVersion=0.2.1alpha installer\SkillLearner.iss
; 먼저 python scripts/build.py 로 dist\SkillLearner 를 만들어야 한다.

#ifndef AppVersion
  #define AppVersion "dev"
#endif

[Setup]
; AppId는 절대 바꾸지 않는다 (바꾸면 업데이트가 아니라 다른 앱으로 설치된다)
AppId={{972268A1-B19D-4CAA-B5DC-9A13DE29AE6E}
AppName=SkillLearner
AppVersion={#AppVersion}
AppPublisher=kimkangrae04-cmyk
AppPublisherURL=https://github.com/kimkangrae04-cmyk/SkillLearner
DefaultDirName={localappdata}\Programs\SkillLearner
DefaultGroupName=SkillLearner
DisableProgramGroupPage=yes
PrivilegesRequired=lowest
OutputDir=..\dist
OutputBaseFilename=SkillLearner-Setup-v{#AppVersion}
Compression=lzma2
SolidCompression=yes
WizardStyle=modern
SetupIconFile=..\skilllearner\assets\app.ico
UninstallDisplayIcon={app}\SkillLearner.exe
UninstallDisplayName=SkillLearner
CloseApplications=yes
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
MinVersion=10.0

[Languages]
#if FileExists(AddBackslash(CompilerPath) + "Languages\Korean.isl")
Name: "korean"; MessagesFile: "compiler:Languages\Korean.isl"
#endif
Name: "english"; MessagesFile: "compiler:Default.isl"

[Tasks]
Name: "desktopicon"; Description: "{cm:CreateDesktopIcon}"; GroupDescription: "{cm:AdditionalIcons}"; Flags: unchecked

[Files]
Source: "..\dist\SkillLearner\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{autoprograms}\SkillLearner"; Filename: "{app}\SkillLearner.exe"
Name: "{autodesktop}\SkillLearner"; Filename: "{app}\SkillLearner.exe"; Tasks: desktopicon

[Run]
Filename: "{app}\SkillLearner.exe"; Description: "{cm:LaunchProgram,SkillLearner}"; Flags: nowait postinstall skipifsilent

[Code]
// 제거를 시작하면 SkillLearner 삭제 마법사를 먼저 띄운다.
// 마법사에서 "삭제 취소"를 누르거나 창을 닫으면(종료 코드 2) 제거를 멈춘다.
function InitializeUninstall(): Boolean;
var
  ResultCode: Integer;
  AppExe: String;
begin
  Result := True;
  if UninstallSilent then
    Exit;
  AppExe := ExpandConstant('{app}\SkillLearner.exe');
  if not FileExists(AppExe) then
    Exit;
  if Exec(AppExe, '--uninstall', ExpandConstant('{app}'), SW_SHOW, ewWaitUntilTerminated, ResultCode) then
    Result := (ResultCode <> 2);
end;
