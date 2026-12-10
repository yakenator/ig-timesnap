@echo off
chcp 65001 >nul
rem 수정일시: 2026-12-10 11:05
rem Windows에서 옮기기용 꾸러미 dist\timesnap-<버전>-windows-<빌드 일시>.zip을 만든다. 인터넷이 되는 Windows PC(파이썬 3.10 이상)에서 돌린다.
rem 맥에서 Wine으로 만들 때는 README '빌드(Windows)'.
rem 꾸러미 = timesnap.exe + drivers\(엣지·크롬 드라이버, 안정판부터 6개 큰 버전) + samples\ + README.md·COMMANDS.md.
rem 폐쇄망 PC에서는 압축을 풀고 timesnap.exe를 더블클릭하면 된다(파이썬·드라이버를 따로 둘 필요 없음).
rem --hide-console hide-early: 더블클릭하면 검은 창 없이 화면만 뜨고, cmd에서 실행하면 명령줄 출력이 그대로 보인다.
rem 빌드 일시(한국 시각)는 꾸러미 이름, 창 제목, timesnap --version에 나온다(packaging\build_info.py).
setlocal
rem 파이썬 출력은 UTF-8로(영문 Windows 기본 cp1252에는 한글이 없어 멈춤)
set PYTHONUTF8=1
cd /d "%~dp0.."
for /f %%s in ('python packaging\build_info.py') do set STAMP=%%s
if not defined STAMP exit /b 1
python -m venv .venv-build || exit /b 1
.venv-build\Scripts\python -m pip install --upgrade pip || exit /b 1
.venv-build\Scripts\python -m pip install . pyinstaller || exit /b 1
rem 셀레늄 매니저는 Windows 것만 남긴다(리눅스·맥 것은 exe만 약 9MB 키움)
for %%d in (linux-arm64 linux-x86_64 macos) do if exist .venv-build\Lib\site-packages\selenium\webdriver\common\%%d rmdir /s /q .venv-build\Lib\site-packages\selenium\webdriver\common\%%d
.venv-build\Scripts\pyinstaller --noconfirm --clean --onefile --hide-console hide-early --name timesnap --collect-all selenium --add-data "src\timesnap\icons;timesnap\icons" src\timesnap\__main__.py || exit /b 1
for /f %%v in ('.venv-build\Scripts\python -c "import timesnap; print(timesnap.__version__)"') do set VERSION=%%v
set PKG=dist\timesnap-%VERSION%-windows-%STAMP%
if exist "%PKG%" rmdir /s /q "%PKG%"
mkdir "%PKG%" || exit /b 1
copy /y dist\timesnap.exe "%PKG%\" >nul || exit /b 1
.venv-build\Scripts\python packaging\fetch_drivers.py "%PKG%\drivers" || exit /b 1
xcopy /e /i /q samples "%PKG%\samples" >nul || exit /b 1
copy /y README.md "%PKG%\" >nul || exit /b 1
copy /y docs\COMMANDS.md "%PKG%\" >nul || exit /b 1
if exist "%PKG%.zip" del "%PKG%.zip"
.venv-build\Scripts\python -m zipfile -c "%PKG%.zip" "%PKG%" || exit /b 1
del src\timesnap\_build.py
echo.
echo 만든 꾸러미: %CD%\%PKG%.zip
