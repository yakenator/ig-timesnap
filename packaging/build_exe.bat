@echo off
chcp 65001 >nul
rem 수정일시: 2026-12-08 10:43
rem Windows에서 실행 파일 하나(dist\timesnap.exe)를 만든다.
rem 인터넷이 되는 Windows PC에서 돌린다(파이썬 3.10 이상). 만든 timesnap.exe와 드라이버만 폐쇄망 PC로 옮긴다.
rem --hide-console hide-early: 더블클릭하면 검은 창 없이 화면만 뜨고, cmd에서 실행하면 명령줄 출력이 그대로 보인다.
setlocal
cd /d "%~dp0.."
python -m venv .venv-build || exit /b 1
.venv-build\Scripts\python -m pip install --upgrade pip || exit /b 1
.venv-build\Scripts\python -m pip install . pyinstaller || exit /b 1
.venv-build\Scripts\pyinstaller --noconfirm --clean --onefile --hide-console hide-early --name timesnap --collect-all selenium src\timesnap\__main__.py || exit /b 1
echo.
echo 만든 파일: %CD%\dist\timesnap.exe
