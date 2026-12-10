; 수정일시: 2026-12-10 11:05
; ig-timesnap 설치 프로그램(Inno Setup 7). 사용자 폴더(%LOCALAPPDATA%\Programs\ig-timesnap)에 관리자 권한 없이 설치하고,
; 시작 메뉴·바탕화면(고를 수 있음) 바로가기와 Windows '앱 및 기능'의 제거를 등록한다.
; 넣는 것: dist\timesnap.exe(Wine 빌드, 엣지 드라이버·아이콘 내장), samples(실행 결과 폴더 timesnap_* 뺌), README.md, COMMANDS.md.
; 아이콘·설치 화면 그림(오른쪽 위 작은 로고, 첫·끝 화면 왼쪽 큰 로고)은 dist\icon\(git 제외, README '빌드(Windows)').
; 빌드: README '빌드(Windows)'. 저장소 폴더에서 ISCC.exe /DVERSION=<버전> /DSTAMP=<빌드 일시> packaging\setup.iss
#ifndef VERSION
  #error VERSION을 /DVERSION=으로 주세요
#endif
#ifndef STAMP
  #error STAMP를 /DSTAMP=로 주세요
#endif

[Setup]
AppId={{6F247E4D-5A89-4DE6-A44E-4A5834DEB092}
AppName=ig-timesnap
AppVersion={#VERSION}
AppVerName=ig-timesnap {#VERSION}
DefaultDirName={autopf}\ig-timesnap
DefaultGroupName=ig-timesnap
DisableProgramGroupPage=yes
PrivilegesRequired=lowest
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
OutputDir=..\dist
OutputBaseFilename=timesnap-{#VERSION}-windows-{#STAMP}-setup
Compression=lzma2/max
SolidCompression=yes
WizardStyle=modern
SetupIconFile=..\dist\icon\timesnap.ico
WizardSmallImageFile=..\dist\icon\wizard_small_55.bmp,..\dist\icon\wizard_small_110.bmp
WizardImageFile=..\dist\icon\wizard_large_164.bmp,..\dist\icon\wizard_large_328.bmp
UninstallDisplayIcon={app}\timesnap.exe
UninstallDisplayName=ig-timesnap {#VERSION}

[Languages]
Name: "korean"; MessagesFile: "compiler:Languages\Korean.isl"

[Tasks]
Name: "desktopicon"; Description: "{cm:CreateDesktopIcon}"; GroupDescription: "{cm:AdditionalIcons}"

[Files]
Source: "..\dist\timesnap.exe"; DestDir: "{app}"; Flags: ignoreversion
Source: "..\samples\*"; DestDir: "{app}\samples"; Excludes: "timesnap_*,.DS_Store"; Flags: ignoreversion recursesubdirs
Source: "..\README.md"; DestDir: "{app}"; Flags: ignoreversion
Source: "..\docs\COMMANDS.md"; DestDir: "{app}"; Flags: ignoreversion

[Icons]
Name: "{autoprograms}\ig-timesnap"; Filename: "{app}\timesnap.exe"; WorkingDir: "{app}"
Name: "{autodesktop}\ig-timesnap"; Filename: "{app}\timesnap.exe"; WorkingDir: "{app}"; Tasks: desktopicon

[Run]
Filename: "{app}\timesnap.exe"; Description: "{cm:LaunchProgram,ig-timesnap}"; Flags: nowait postinstall skipifsilent
