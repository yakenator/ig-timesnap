# ig-timesnap

수정일시: 2026-12-10 11:07

웹 화면 절차를 화면에서 녹화·편집하고, 실행하면서 부분 캡처를 엑셀에 붙여 저장한다. 같은 절차를 테이블 목록만큼 되풀이해
증적 엑셀에 테이블마다 한 줄(칸은 excelText 글·capture 캡처를 열 이름으로, 예: 테이블명 · 삭제 전 · 삭제 명령 · 삭제 후)을 만든다. 셀레늄 IDE로 녹화한 `.side`도 가져오거나 바로 실행한다.
Windows PC는 설치 프로그램(`timesnap-<버전>-windows-<빌드 일시>-setup.exe`)으로 설치한다(파이썬·드라이버를 따로 둘 필요 없음). 맥은 `timesnap` 실행 파일. 엑셀이 깔려 있지 않아도 된다.

## 상태

| 단계 | 상태 |
|---|---|
| 실행(명령 59개, 실패·SKIP 규칙), 캡처(보이는 화면·페이지·노드·여러 노드·영역), 실행 기록 엑셀 | 완료 |
| 테이블 반복 + 증적 엑셀(saveExcel마다 한 줄, 칸은 열 이름으로 맞춤, 없으면 만들고 있으면 아래에 더함) | 완료 |
| 시나리오 파일(.json: 준비·테이블마다 단계와 화면 입력값) | 완료 |
| 녹화(클릭·입력·선택·Enter·프레임·새 창·주소 이동·캡처 고르기) | 완료(맥 크롬에서 녹화 → 다시 실행 확인) |
| 화면(녹화·편집·시험·실행) | 완료(맥에서 단추 동작 확인, 화면 모양은 Windows에서 확인 전) |
| Windows 설치 프로그램(맥에서 Wine으로 PyInstaller + Inno Setup 7, `packaging/setup.iss`) | 완료(Wine에서 설치·제거 확인) |
| Windows 꾸러미(Windows PC에서 `packaging/build_exe.bat`) | 실행 파일 + 드라이버 + 예제 |
| 맥 실행 파일 빌드(`packaging/build_mac.sh`) | 완료(arm64) |
| 실제 업무 화면 녹화·실행 | 예정 |

## 준비

1. 브라우저: 엣지(기본) 또는 크롬.
2. 드라이버: 브라우저와 큰 버전이 같은 `msedgedriver.exe`(엣지) 또는 `chromedriver.exe`(크롬).
   Wine으로 만든 `timesnap.exe`에는 엣지 드라이버(반입본은 130.0.2849.80)가 들어 있어 따로 두거나 고르지 않아도 된다.
   `build_exe.bat` 꾸러미는 `drivers\엣지·크롬\<큰 버전>\`에 안정판부터 6개 큰 버전(약 6개월)이 들어 있다.
   실행할 때 설치된 브라우저 버전(레지스트리, 없으면 설치 폴더 이름)에 맞는 것을 고른다. 브라우저가 그보다 오래됐거나 새로우면 그 큰 버전의
   드라이버를 `timesnap.exe` 옆에 두거나 화면의 '드라이버'(명령줄은 `--driver`)로 정한다(옆에 둔 것이 먼저).
   맥은 `.exe` 없는 같은 이름을 실행 파일 옆에 둔다.

## 화면으로 쓰기

설치: `…-setup.exe`를 실행하면 사용자 폴더(`%LOCALAPPDATA%\Programs\ig-timesnap`)에 관리자 권한 없이 설치되고, 시작 메뉴와
바탕화면(설치 때 끌 수 있음)에 ig-timesnap이 생긴다. 예제는 설치 폴더의 `samples`. 지우기는 Windows '앱 및 기능'의 ig-timesnap
(로그인 유지 프로필 `%USERPROFILE%\.ig-timesnap`과 실행 결과 폴더는 남는다).

시작 메뉴·바탕화면의 ig-timesnap(또는 `timesnap.exe`)을 누른다(시나리오 `.json`이나 `.side`를 끌어다 놓으면 그 파일을 연 채로 뜬다).

단추·구역 제목·탭·오른쪽 클릭 메뉴의 글 왼쪽에 아이콘이 붙는다(Material Icons, 한 색. 녹화만 빨강).

화면은 두 모드다. 켜면 최소 기능이고, 위쪽 '최대 기능'·'최소 기능' 단추로 오간다(창 크기는 모드마다 기억). 최대 기능에서 창을 넓히면 단계 표 쪽만 넓어지고 테이블 목록 칸은 그 폭 그대로다(칸 사이를 끌어 바꾼 폭은 기억).

| 모드 | 보이는 것 |
|---|---|
| 최소 기능(기본) | '시나리오 열기', 테이블 목록('파일 열기' 또는 직접 입력), '시작'·'멈춤'·'증적 엑셀 열기'·'결과 폴더 열기', 진행 기록 |
| 최대 기능 | 위에 더해 새로·저장·이름·시작 주소, 브라우저·드라이버 설정, 녹화, 단계 편집, 증적 엑셀 경로 |

최소 기능으로 돌리기: '시나리오 열기' → 테이블 목록을 불러오거나 적기 → '시작'. 최소 기능에서 고친 테이블 목록은 그 실행에만
쓰고 시나리오 파일에는 저장하지 않는다(브라우저·증적 엑셀 경로 같은 설정은 시나리오에 저장된 값).

최대 기능으로 시나리오 만들기:

1. 시작 주소, 브라우저, 드라이버를 적는다(주소에 http://가 없으면 붙인다). '로그인 유지'를 켜면 녹화 때 한 로그인(SSO 등)이 실행 때도 남는다.
2. '브라우저 열기' → '녹화 시작'. '준비' 탭에서 접속·화면 이동을 하고, '테이블마다' 탭으로 바꿔 쿼리 입력·실행을 한다.
   동작은 지금 탭의 고른 단계 아래에 들어간다.
3. 캡처할 때 '캡처'의 '요소'·'여러 요소'·'영역'을 누르고 브라우저에서 고른다. 테이블 하나의 캡처를 다 넣었으면 '엑셀 저장 넣기'.
   증적 엑셀에 글 칸(예: 테이블명 = `${table}`)이 필요하면 '엑셀 글 넣기'.
   '시간 자동'(기본 켬)이면 동작 사이에 1초 넘게 걸린 시간이 pause로 들어간다. 직접 넣을 때는 '시간지연 넣기'(초).
4. '녹화 멈춤' 뒤 편집: '찾아 바꾸기'로 녹화 때 쓴 테이블 이름 → `${table}`, 쿼리가 녹화 때보다 오래 걸릴 수 있으면
   실행 클릭 뒤 pause를 결과를 기다리는 단계(`waitForText` 등)로, capture 값에 증적 엑셀 열 이름(예: 삭제 전·삭제 명령·삭제 후)을 적는다. '고른 단계 시험'으로 확인.
   단계 표에서 오른쪽 클릭하면 메뉴가 뜬다.
   - '테이블 마다로 복사'(준비 탭만): 고른 단계를 테이블마다 탭의 고른 단계 아래(고른 단계가 없으면 끝)에 복사하고 그 탭으로 옮겨 간다.
   - '대기시간 통일하기'(두 탭): 고른 단계 중 pause의 시간을 물어본 초로 맞춘다. 설명이 `n초 기다림`이면 설명의 초도 바꾼다.
5. 오른쪽에 테이블 목록(한 줄에 하나, '파일 열기'로 불러와도 됨)과 증적 엑셀 경로를 적고 저장 → '시작'.
   테이블 수를 확인하고, `${password}`가 있으면 비밀번호를 묻는다(저장하지 않음). 끝나면 '증적 엑셀 열기'.

녹화 규칙·한계와 시나리오 형식: [docs/COMMANDS.md](docs/COMMANDS.md) 5·6절

## 명령줄로 쓰기

```
timesnap run 증적.json --tables tables.txt --excel D:\증적\truncate.xlsx   # 시나리오, 테이블 반복
timesnap run 업무.side --suite 일상점검 --capture snap                   # .side 묶음 하나
timesnap run 쿼리.side --setup 준비 --each 테이블 --tables tables.txt     # .side 테이블 반복
timesnap list 업무.side                                                  # .side 테스트·묶음 목록
```

| 옵션 | 뜻 |
|---|---|
| `--tables`, `--excel` | 테이블 목록(파일 또는 쉼표 목록), 증적 엑셀(docs/COMMANDS.md 4절) |
| `--suite`, `--test`, `--setup`, `--each` | .side에서 돌릴 묶음·테스트 |
| `--browser edge\|chrome`, `--driver` | 브라우저(기본 edge), 드라이버 파일 경로 |
| `--profile default\|폴더` | 로그인 유지 프로필(default는 사용자 폴더의 `.ig-timesnap` 아래) |
| `--capture all\|snap\|none` | 캡처 모드(기본: .side만 all, 시나리오·테이블 반복 snap) |
| `--headless`, `--window 1920x1080` | 창 없이 실행, 창 크기 |
| `--base-url` | 상대 주소 기준(없으면 파일의 url) |
| `--timeout` | 요소를 기다리는 최대 초(기본 10) |
| `--out` | 결과 폴더(없으면 `timesnap_<이름>_<시각>`, 화면은 시나리오 파일 옆) |

`${password}`는 명령줄에서 `TIMESNAP_PASSWORD` 환경변수로 준다.

## 결과

| 파일 | 내용 |
|---|---|
| 증적 엑셀(테이블 반복) | saveExcel마다 한 줄(시트 = 대상, 비우면 '증적'). 칸은 excelText(대상 = 열 이름, 값 = 글)와 capture(값 = 열 이름)로만 정하고, 1행 머리의 열 이름으로 찾아 넣음(처음 보는 이름은 열을 더함). 자동 칸 없음 |
| `<이름>_<시각>.xlsx` | 실행 기록: 요약 시트 + 테스트마다 단계 표와 캡처 |
| `screenshots/` | 캡처 PNG(테스트별 폴더, 단계 번호 순) |

## 빌드(Windows)

둘 중 하나로 만든다.

| 방법 | 받는 곳 |
|---|---|
| 맥에서 Wine(아래, 반입본) | `dist/timesnap-<버전>-windows-<빌드 일시>-setup.exe`(설치 프로그램 하나) |
| 인터넷이 되는 Windows PC(파이썬 3.10 이상)에서 `packaging\build_exe.bat` | `dist\timesnap-<버전>-windows-<빌드 일시>.zip`(설치 없이 푸는 꾸러미) |

맥에서 Wine으로 만들 때는 Wine 접두사에 Windows 파이썬 3.12와 selenium·openpyxl·pillow·pyinstaller, Inno Setup 7(`C:\InnoSetup7`)을
깔아 두고, selenium의 `webdriver/common` 아래 셀레늄 매니저는 `windows` 폴더만 남긴다(리눅스·맥 것은 exe만 약 9MB 키움).
`wine`은 Gcenx Wine 앱이면 `~/Applications/Wine Devel.app/Contents/Resources/wine/bin/wine`. `dist/`는 git 제외이고 빌드 전에 둘 것:

- `dist/drivers/edge/<큰 버전>/msedgedriver.exe`: exe에 넣을 엣지 드라이버(정확한 버전은
  `https://msedgedriver.microsoft.com/130.0.2849.80/edgedriver_win64.zip`처럼 받음)
- `dist/icon/`: 실행 파일·창 아이콘과 설치 화면 그림(오른쪽 위 작은 로고, 첫·끝 화면 왼쪽 큰 로고).
  로고 PNG로 `python packaging/make_icon.py <로고.png>`(pillow 필요)

저장소 폴더에서:

```
python3 packaging/build_info.py        # 빌드 일시를 src/timesnap/_build.py에 적고 도장(예: 20261210_1106)을 출력
WINEPREFIX=~/.wine-timesnap wine 'C:\Python312\python.exe' -m PyInstaller --noconfirm --clean --onefile \
  --hide-console hide-early --name timesnap --icon dist/icon/timesnap.ico --collect-all selenium \
  --add-data 'dist/drivers;drivers' --add-data 'dist/icon/timesnap.ico;icon' --add-data 'dist/icon/timesnap.png;icon' \
  --add-data 'src/timesnap/icons;timesnap/icons' --paths src src/timesnap/__main__.py
rm src/timesnap/_build.py
WINEPREFIX=~/.wine-timesnap wine dist/timesnap.exe --version   # ig-timesnap 0.3.1 (빌드 …)
WINEPREFIX=~/.wine-timesnap wine 'C:\InnoSetup7\ISCC.exe' /Q /DVERSION=0.3.1 /DSTAMP=<도장> 'packaging\setup.iss'
```

설치 프로그램(`packaging/setup.iss`)은 `timesnap.exe`·`samples`(실행 결과 폴더 `timesnap_*` 뺌)·`README.md`·`COMMANDS.md`를 넣고,
한국어 화면, 사용자 폴더 설치, 시작 메뉴·바탕화면 바로가기, '앱 및 기능' 제거 등록을 한다.

빌드 일시(한국 시각, 예: `20261210_1106`)는 설치 프로그램·꾸러미 이름에 붙고, 창 제목과 `timesnap --version`에는
`ig-timesnap 0.3.1 (빌드 2026-12-10 11:06)`처럼 나온다. 실행 파일 이름은 늘 `timesnap.exe`다.

| 설치 폴더·꾸러미 안 | 내용 |
|---|---|
| `timesnap.exe` | 실행 파일(파이썬·화면 포함, Wine 빌드는 엣지 드라이버·아이콘도 포함). 더블클릭하면 화면만 뜨고(검은 창 없음), cmd에서 `timesnap run …`이면 명령줄 출력이 보인다 |
| `drivers\edge\<큰 버전>\msedgedriver.exe`, `drivers\chrome\<큰 버전>\chromedriver.exe` | `build_exe.bat`만: 안정판부터 6개 큰 버전, 받은 버전은 `drivers\버전.txt` |
| `samples\`, `README.md`, `COMMANDS.md` | 예제와 설명 |

폐쇄망 PC에는 압축을 푼 폴더를 통째로 옮긴다(`drivers` 폴더가 있으면 `timesnap.exe`와 같은 폴더에 있어야 함).

## 빌드(맥)

인터넷이 되는 맥(파이썬 3.10 이상)에서:

```
packaging/build_mac.sh
PYTHON=/opt/homebrew/bin/python3.12 packaging/build_mac.sh   # 파이썬을 지정할 때(맥 기본 python3는 3.9라 안 됨)
```

| 만들어지는 것 | 내용 |
|---|---|
| `dist/timesnap` | 실행 파일 하나 |
| `dist/timesnap-<버전>-macos-<CPU>-<빌드 일시>.zip` | 옮기기용 압축(실행 권한 유지) |

- 빌드한 맥의 CPU에서만 돈다(arm64 = M 칩, x86_64 = 인텔). 인텔 맥용은 인텔 맥에서 빌드한다.
- 서명하지 않은 파일이라 다른 맥으로 내려받아 옮기면 막힐 수 있다. 그때는 실행 파일과 드라이버 모두
  `xattr -d com.apple.quarantine timesnap chromedriver`로 푼다.
- 실행: `./timesnap`(화면), `./timesnap run 업무.json --browser chrome`(엣지면 `msedgedriver`, 크롬이면 `chromedriver`를 옆에 둠).

## 개발

```
python -m venv .venv
.venv/bin/pip install -e .
.venv/bin/python -m timesnap                     # 화면
.venv/bin/python -m timesnap run samples/demo_query.json --tables samples/tables.txt --browser chrome --driver <chromedriver 경로>
```

- 화면은 tkinter를 쓴다(python.org 파이썬과 Windows 파이썬에는 들어 있음). uv로 받은 파이썬의 가상환경에서는
  `TCL_LIBRARY`·`TK_LIBRARY`를 그 파이썬의 `lib/tcl8.6`·`lib/tk8.6`으로 지정해야 화면이 뜬다.
- 예제 화면은 `python -m http.server 8765 -d samples/demo_site`로 띄운다.

| 예제 | 내용 |
|---|---|
| `samples/demo_query.json` + `samples/tables.txt` | 시나리오: 쿼리 콘솔에서 테이블마다 건수 → TRUNCATE → 건수 캡처, 증적 엑셀 테이블마다 한 줄(테이블명·삭제 전·삭제 명령·삭제 후) |
| `samples/demo_query.side` | 같은 절차를 셀레늄 IDE 형식으로(`--setup 준비 --each 테이블`) |
| `samples/demo.side` | 조회·새 창·실패 예(노드·영역·페이지 캡처) |

## 구성

| 파일 | 역할 |
|---|---|
| `src/timesnap/gui.py` | 화면: 녹화·편집·시험·실행 |
| `src/timesnap/icons/` | 화면 아이콘(Material Icons 16px 한 색, Apache 2.0 `LICENSE`) |
| `src/timesnap/recorder.py` | 녹화: 브라우저에 넣는 녹화 스크립트, 동작 → 단계, 캡처 고르기 |
| `src/timesnap/scenario.py` | 시나리오 파일(.json) 읽기·쓰기, .side 가져오기 |
| `src/timesnap/side.py` | .side 읽기 |
| `src/timesnap/locator.py` | 찾기 표현(id=, css=, xpath= …) |
| `src/timesnap/runner.py` | 명령 실행, 실패 규칙, 변수, 캡처 모으기 |
| `src/timesnap/capture.py` | 캡처 문법과 캡처(크롬·엣지는 CDP로 화면 밖까지) |
| `src/timesnap/report.py` | 실행 기록 엑셀, 증적 엑셀 |
| `src/timesnap/driver.py` | 브라우저·드라이버(설치된 브라우저 버전에 맞는 드라이버 고르기) |
| `packaging/` | 빌드: `setup.iss`(Windows 설치 프로그램), `make_icon.py`(아이콘), `build_exe.bat`(Windows 꾸러미), `fetch_drivers.py`(드라이버 받기), `build_info.py`(빌드 일시), `build_mac.sh` |
| `src/timesnap/cli.py` | 명령줄, 실행 흐름(테이블 반복) |
