# ig-timesnap 명령·캡처·테이블 반복

수정일시: 2026-12-08 09:36

## 1. 실행 규칙

| 항목 | 규칙 |
|---|---|
| 실패 | `assert*`나 일반 명령이 실패하면 그 테스트를 멈추고 다음 테스트로 간다. `verify*`는 실패로 적고 계속한다 |
| 지원 안 하는 명령 | SKIP으로 적고 계속한다 |
| 꺼 둔 명령 | 셀레늄 IDE에서 꺼 둔 명령(`//`로 시작)은 건너뛴다 |
| 요소 찾기 | 대상(target)을 `--timeout`초(기본 10)까지 기다리고, 없으면 녹화 때 함께 남은 다른 찾기 표현을 바로 본다 |
| 변수 | `store*`로 담은 값을 `${이름}`으로 쓴다. 테이블 반복에서는 `${table}`에 테이블 이름이 들어간다 |
| 키 | `type`·`sendKeys` 값의 `${KEY_ENTER}`, `${KEY_TAB}` 같은 이름은 키로 바뀐다 |
| type | 칸을 비우고(clear, 그다음 전체 선택 후 지우기) 입력한다. clear가 안 먹는 쿼리 편집기도 비워진다 |
| 새 창 | 녹화 때 "새 창 열림"이 표시된 명령은 새 창을 기다려 그 창 이름 변수에 담는다(`selectWindow handle=${이름}`) |
| 종료 코드 | 모두 성공 0, 실패가 있으면 1, 입력·준비 오류 2 |

## 2. 지원 명령

| 구분 | 명령 |
|---|---|
| 이동·창 | open, setWindowSize, selectWindow, selectFrame, close |
| 누르기 | click, clickAt, doubleClick, doubleClickAt, mouseOver |
| 입력 | type, sendKeys, select, addSelection, check, uncheck, submit |
| 기다리기 | pause, waitForElementPresent, waitForElementVisible, waitForElementNotPresent, waitForElementNotVisible, waitForElementEditable |
| 확인(assert·verify) | Text, NotText, Title, Value, ElementPresent, ElementNotPresent, Checked, NotChecked |
| 알림 창 | assertAlert, assertConfirmation, webdriverChooseOkOnVisibleConfirmation, webdriverChooseCancelOnVisibleConfirmation |
| 변수 | store, storeText, storeValue, storeTitle, storeAttribute, storeWindowHandle |
| 스크립트 | executeScript, runScript |
| 캡처 | echo(대상이 `snap …`일 때) |

## 3. 캡처

### 3.1 캡처 모드(`--capture`)

| 모드 | 찍는 것 |
|---|---|
| all(기본) | 단계마다 보이는 화면 + snap 지정 |
| snap(테이블 반복 기본) | snap 지정과 실패 단계 화면만 |
| none | 찍지 않음 |

### 3.2 snap 지정

셀레늄 IDE에서 `echo` 명령의 대상(target)에 적거나, 아무 명령의 설명(comment)에 적는다(그 명령 다음에 찍음).
`echo`의 값(value)은 캡처 설명으로 엑셀에 적힌다(`${table}` 같은 변수도 바뀜).

| 적는 글 | 찍는 것 |
|---|---|
| `snap` | 보이는 화면 |
| `snap page` | 페이지 전체(스크롤 아래까지) |
| `snap css=table.result` | 그 노드만. 화면보다 큰 표도 한 장(크롬·엣지) |
| `snap id=grid`, `snap //table[1]` | 찾기 표현은 셀레늄 IDE와 같음(id·name·css·xpath·linkText·partialLinkText) |
| `snap css=#msg & css=#grid` | 여러 노드를 감싸는 영역 한 장(결과 글과 표 함께) |
| `snap region=0,200,800,400` | 페이지 좌표(CSS 픽셀) 영역 x,y,너비,높이 |

## 4. 테이블 반복

같은 절차(건수 → TRUNCATE → 건수 등)를 테이블 목록만큼 되풀이하고, 테이블마다 증적 엑셀 시트 하나에 그 테이블 캡처를 붙인다.

```
timesnap run 쿼리.side --setup 준비 --each 테이블 --tables tables.txt --excel D:\증적\truncate.xlsx
```

| 옵션 | 뜻 |
|---|---|
| `--setup 테스트` | 처음 한 번 돌릴 테스트(접속·화면 이동). 여러 번 줄 수 있음. 실패하면 테이블 반복을 하지 않음 |
| `--each 테스트` | 테이블마다 돌릴 테스트. 안에서 `${table}`로 테이블 이름을 씀. 한 테이블이 실패해도 다음 테이블로 감 |
| `--tables` | `TB_A,TB_B`처럼 쉼표 목록, 또는 한 줄에 하나씩 적은 파일(빈 줄·`#` 뒤 무시) |
| `--excel` | 증적 엑셀. 없으면 만들고, 있으면 시트를 더함. 같은 이름 시트가 있으면 `이름~2`로 더함(지우지 않음). 없으면 결과 폴더의 `<프로젝트>_증적_<시각>.xlsx` |

- 증적 시트: 테이블 이름, 실행 시각, 결과(PASS·FAIL), 실패 단계, 그리고 snap 캡처를 찍은 순서대로 설명과 함께 위에서 아래로.
- 테이블 하나가 끝날 때마다 저장한다. 엑셀에서 파일을 열어 두면 저장이 안 되므로 시작 전에 확인하고, 도중에 저장이 안 되면 남은 테이블은 하지 않는다.
- 실행 기록 엑셀(모든 단계·캡처)은 따로 결과 폴더에 남는다.

### 4.1 .side 녹화 예(samples/demo_query.side)

`준비` 테스트

| 명령 | 대상 | 값 |
|---|---|---|
| open | / | |
| click | linkText=쿼리 콘솔 | |
| waitForElementVisible | id=sql | 5000 |

`테이블` 테스트(건수·비우기·건수 각각 뒤에 snap)

| 명령 | 대상 | 값 |
|---|---|---|
| type | id=sql | SELECT COUNT(*) FROM ${table} |
| click | id=run | |
| waitForElementPresent | css=#msg.done | 10000 |
| echo | snap css=#sql & css=#msg & css=#grid | ${table} 건수(비우기 전) |
| type | id=sql | TRUNCATE TABLE ${table} |
| click | id=run | |
| waitForElementPresent | css=#msg.done | 10000 |
| echo | snap css=#sql & css=#msg & css=#grid | ${table} TRUNCATE |
| type | id=sql | SELECT COUNT(*) FROM ${table} |
| click | id=run | |
| waitForElementPresent | css=#msg.done | 10000 |
| echo | snap css=#sql & css=#msg & css=#grid | ${table} 건수(비운 뒤) |
| verifyText | css=#grid tbody td | 0 |

녹화할 때는 테이블 이름 자리에 실제 이름이 들어가므로 녹화 뒤 `${table}`로 바꾼다. 실행 뒤 결과를 기다리는 방법은 화면마다
다르다(결과 영역이 새로 생기면 `waitForElementPresent`, 아니면 `pause 2000`처럼 시간으로).
