# ig-timesnap

수정일시: 2026-12-08 09:41

셀레늄 IDE로 녹화한 웹 화면 절차(.side)를 실행하면서 화면을 캡처하고, 캡처를 엑셀에 붙여 저장한다.
Windows PC는 `timesnap.exe`, 맥은 `timesnap` 실행 파일 하나로 돈다. 엑셀이 깔려 있지 않아도 된다.

## 상태

| 단계 | 상태 |
|---|---|
| .side 실행(명령 52개, 실패·SKIP 규칙) | 완료 |
| 캡처: 보이는 화면·페이지 전체·노드·여러 노드·좌표 영역 | 완료 |
| 실행 기록 엑셀(요약 + 테스트별 단계·캡처) | 완료 |
| 테이블 반복 + 증적 엑셀(테이블마다 시트, 없으면 만들고 있으면 더함) | 완료 |
| Windows 실행 파일 빌드(`packaging/build_exe.bat`) | 스크립트만, Windows에서 빌드 확인 전 |
| 맥 실행 파일 빌드(`packaging/build_mac.sh`) | 완료(arm64에서 빌드·예제 실행 확인) |
| 실제 업무 화면 .side 녹화·실행 | 예정 |

## 준비

1. 브라우저: 엣지(기본) 또는 크롬.
2. 드라이버: 브라우저 버전과 같은 버전의 `msedgedriver.exe`(엣지) 또는 `chromedriver.exe`(크롬). 맥은 `.exe` 없는 같은 이름.
   폐쇄망에서는 자동으로 받지 못하므로 실행 파일과 같은 폴더에 두거나 `--driver`로 준다.
3. 녹화: 셀레늄 IDE(브라우저 확장)로 절차를 녹화해 `.side`로 저장한다. 캡처할 곳에 `echo` 명령을 넣고 대상에 `snap …`을 적는다.

## 사용

```
timesnap run 업무.side                                   # 모든 테스트, 단계마다 캡처
timesnap run 업무.side --suite 일상점검 --capture snap   # 묶음 하나, snap 지정만 캡처
timesnap run 쿼리.side --setup 준비 --each 테이블 --tables tables.txt --excel D:\증적\truncate.xlsx
timesnap list 업무.side                                  # 테스트·묶음 목록
```

`.side` 파일을 `timesnap.exe` 위에 끌어다 놓아도 기본값으로 돈다.

| 옵션 | 뜻 |
|---|---|
| `--suite`, `--test` | 돌릴 묶음·테스트(없으면 전부) |
| `--tables`, `--setup`, `--each`, `--excel` | 테이블 반복(docs/COMMANDS.md 4절) |
| `--browser edge\|chrome` | 브라우저(기본 edge) |
| `--driver` | 드라이버 파일 경로 |
| `--capture all\|snap\|none` | 캡처 모드(기본 all, 테이블 반복은 snap) |
| `--headless`, `--window 1920x1080` | 창 없이 실행, 창 크기 |
| `--base-url` | 상대 주소 기준(없으면 .side의 url) |
| `--timeout` | 요소를 기다리는 최대 초(기본 10) |
| `--out` | 결과 폴더(없으면 `timesnap_<프로젝트>_<시각>`) |

## 결과

| 파일 | 내용 |
|---|---|
| 증적 엑셀(테이블 반복) | 테이블마다 시트 하나: 결과, 실패 단계, snap 캡처를 찍은 순서대로 |
| `<프로젝트>_<시각>.xlsx` | 실행 기록: 요약 시트 + 테스트마다 단계 표와 캡처 |
| `screenshots/` | 캡처 PNG(테스트별 폴더, 단계 번호 순) |

명령·snap 문법·테이블 반복 자세한 내용: [docs/COMMANDS.md](docs/COMMANDS.md)

## 빌드(Windows)

인터넷이 되는 Windows PC(파이썬 3.10 이상)에서:

```
packaging\build_exe.bat
```

`dist\timesnap.exe`가 만들어진다. 이 파일과 드라이버만 폐쇄망 PC로 옮긴다.

## 빌드(맥)

인터넷이 되는 맥(파이썬 3.10 이상)에서:

```
packaging/build_mac.sh
PYTHON=/opt/homebrew/bin/python3.12 packaging/build_mac.sh   # 파이썬을 지정할 때(맥 기본 python3는 3.9라 안 됨)
```

| 만들어지는 것 | 내용 |
|---|---|
| `dist/timesnap` | 실행 파일 하나(약 26MB) |
| `dist/timesnap-<버전>-macos-<CPU>.zip` | 옮기기용 압축(실행 권한 유지) |

- 빌드한 맥의 CPU에서만 돈다(arm64 = M 칩, x86_64 = 인텔). 인텔 맥용은 인텔 맥에서 빌드한다.
- 서명하지 않은 파일이라 다른 맥으로 내려받아 옮기면 막힐 수 있다. 그때는 실행 파일과 드라이버 모두
  `xattr -d com.apple.quarantine timesnap chromedriver`로 푼다.
- 실행: `./timesnap run 업무.side --browser chrome`(엣지면 `msedgedriver`, 크롬이면 `chromedriver`를 옆에 둠).

## 개발

```
python -m venv .venv
.venv/bin/pip install -e .
.venv/bin/python -m timesnap run samples/demo.side --browser chrome --driver <chromedriver 경로>
```

예제 화면은 `python -m http.server 8765 -d samples/demo_site`로 띄운다.

| 예제 | 내용 |
|---|---|
| `samples/demo.side` | 조회·새 창·실패 예(노드·영역·페이지 캡처) |
| `samples/demo_query.side` + `samples/tables.txt` | 쿼리 콘솔에서 테이블마다 건수 → TRUNCATE → 건수 캡처 |

## 구성

| 파일 | 역할 |
|---|---|
| `src/timesnap/side.py` | .side 읽기 |
| `src/timesnap/locator.py` | 찾기 표현(id=, css=, xpath= …) |
| `src/timesnap/runner.py` | 명령 실행, 실패 규칙, 변수, 단계 캡처 |
| `src/timesnap/capture.py` | snap 문법과 캡처(크롬·엣지는 CDP로 화면 밖까지) |
| `src/timesnap/report.py` | 실행 기록 엑셀, 증적 엑셀 |
| `src/timesnap/driver.py` | 브라우저·드라이버 |
| `src/timesnap/cli.py` | 명령줄, 테이블 반복 |
