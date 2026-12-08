# ig-timesnap 명령·캡처·테이블 반복·녹화

수정일시: 2026-12-08 14:15

## 1. 실행 규칙

| 항목 | 규칙 |
|---|---|
| 실패 | `assert*`나 일반 명령이 실패하면 그 테스트를 멈추고 다음 테스트로 간다. `verify*`는 실패로 적고 계속한다 |
| 지원 안 하는 명령 | SKIP으로 적고 계속한다 |
| 꺼 둔 명령 | 명령 이름이 `//`로 시작하면(셀레늄 IDE에서 끈 명령, 화면의 '켜기·끄기') 건너뛴다 |
| 요소 찾기 | 대상(target)을 기다림 초(`--timeout`, 기본 10)까지 기다리고, 없으면 녹화 때 함께 남은 다른 찾기 표현을 바로 본다 |
| 변수 | `store*`로 담은 값을 `${이름}`으로 쓴다. 테이블 반복에서는 `${table}`에 테이블 이름이 들어간다 |
| 비밀번호 | `${password}`는 실행할 때 화면에서 묻거나 `TIMESNAP_PASSWORD` 환경변수로 준다. 파일에 남지 않는다 |
| 키 | `type`·`sendKeys` 값의 `${KEY_ENTER}`, `${KEY_CONTROL}`, `${KEY_TAB}` 같은 이름은 키로 바뀐다 |
| type | 칸을 비우고(clear, 그다음 전체 선택 후 지우기) 입력한다. clear가 안 먹는 쿼리 편집기도 비워진다 |
| 새 창 | 새 창을 연 명령(opensWindow)은 새 창을 기다려 창 이름 변수에 담는다(`selectWindow handle=${이름}`) |
| 멈춤 | 화면의 '멈춤'은 지금 단계가 끝나면 멈추고 남은 테이블은 하지 않는다(결과 STOP) |
| pause | 값(밀리초)만큼 기다린다. 값이 비면 대상(셀레늄 IDE `.side`는 대상에 적음) |
| 실행 중 고치기 | 화면에서 실행하는 동안 단계를 고쳐 '적용'하면 아직 안 돈 단계부터 바로 쓴다. 더하거나 지운 단계는 다음 테이블부터 |
| 끝 코드 | 모두 성공 0, 실패·멈춤이 있으면 1, 입력·준비 오류 2 |

## 2. 지원 명령(59개)

| 구분 | 명령 |
|---|---|
| 이동·창 | open, goBack, goForward, refresh, setWindowSize, selectWindow, selectFrame, close |
| 누르기 | click, clickAt, doubleClick, doubleClickAt, mouseOver |
| 입력 | type, sendKeys, select, addSelection, check, uncheck, submit |
| 기다리기 | pause, waitForElementPresent, waitForElementVisible, waitForElementNotPresent, waitForElementNotVisible, waitForElementEditable, waitForText |
| 확인(assert·verify) | Text, NotText, Title, Value, ElementPresent, ElementNotPresent, Checked, NotChecked |
| 알림 창 | assertAlert, assertConfirmation, webdriverChooseOkOnVisibleConfirmation, webdriverChooseCancelOnVisibleConfirmation |
| 변수 | store, storeText, storeValue, storeTitle, storeAttribute, storeWindowHandle |
| 스크립트 | executeScript, runScript |
| 캡처·엑셀 | capture, echo(대상이 `snap …`일 때), excelText, saveExcel |

| 명령 | 대상 | 값 |
|---|---|---|
| waitForText | 찾기 표현 | 그 요소 글에 이 값이 나올 때까지 기다림(쿼리 결과 기다리기). 최대 기다림 초 |
| capture | 3.2절 캡처 대상 | 증적 엑셀 열 이름(비우면 `캡처 n`). 실행 기록 엑셀에는 캡처 설명으로 적힘 |
| excelText | 증적 엑셀 열 이름 | 그 칸에 넣을 글(`${table}` 같은 변수도 바뀜) |
| saveExcel | 증적 엑셀 시트 이름(비우면 `증적`) | (쓰지 않음) |

## 3. 캡처

### 3.1 캡처 모드(`--capture`)

| 모드 | 찍는 것 |
|---|---|
| all(.side만 돌릴 때 기본) | 단계마다 보이는 화면 + 캡처 지정 |
| snap(시나리오·테이블 반복 기본) | 캡처 지정과 실패 단계 화면만 |
| none | 찍지 않음 |

### 3.2 캡처 지정

`capture` 단계(화면의 '캡처 고르기'가 만듦), 또는 셀레늄 IDE에서 `echo` 대상이나 아무 명령의 설명(comment)에 `snap …`을 적는다.
`capture`·`echo`의 값(value)은 증적 엑셀 열 이름이다(4절). 실행 기록 엑셀에는 캡처 설명으로도 적힌다(`${table}` 같은 변수도 바뀜).
설명(comment)의 `snap …`은 열 이름이 없어 `캡처 n` 칸에 들어간다.

| capture 대상 | echo·설명에 적는 글 | 찍는 것 |
|---|---|---|
| (비움) | `snap` | 보이는 화면 |
| `page` | `snap page` | 페이지 전체(스크롤 아래까지) |
| `css=table.result` | `snap css=table.result` | 그 노드만. 화면보다 큰 표도 한 장(크롬·엣지) |
| `id=grid`, `//table[1]` | `snap id=grid` | 찾기 표현은 셀레늄 IDE와 같음(id·name·css·xpath·linkText·partialLinkText) |
| `id=msg & id=grid` | `snap css=#msg & css=#grid` | 여러 노드를 감싸는 영역 한 장(결과 글과 표 함께) |
| `region=0,200,800,400` | `snap region=0,200,800,400` | 페이지 좌표(CSS 픽셀) 영역 x,y,너비,높이 |

프레임 안 요소도 찍는다(프레임 위치를 더해 페이지 좌표로 바꿈).

## 4. 테이블 반복과 증적 엑셀

같은 절차(건수 → TRUNCATE → 건수 등)를 테이블 목록만큼 되풀이하고, 증적 엑셀에 `saveExcel` 단계마다 한 줄을 붙인다.
엑셀의 칸은 단계로만 정한다. 자동으로 넣는 칸은 없다.

| 단계 | 넣는 칸 |
|---|---|
| `excelText` 대상 = 열 이름, 값 = 글 | 그 열에 글(예: `excelText 테이블명 ${table}`) |
| `capture` 값 = 열 이름 | 그 열에 캡처(값이 비면 `캡처 n`, n = 그 줄 안 캡처 순번) |
| `saveExcel` 대상 = 시트 이름 | 그때까지 모은 칸을 그 시트(비우면 `증적`)에 한 줄로 붙이고 비움 |

- 칸은 1행 머리의 열 이름으로 찾아 넣는다. 처음 보는 이름이면 오른쪽 끝에 열을 더한다. 그래서 중간 캡처가 빠져도 칸이
  밀리지 않는다. 한 줄 안에서 같은 이름이 또 나오면 `이름 2`로 붙는다.
- 열 순서는 처음 나온 순서다. 테이블명을 첫 칸에 두려면 `excelText`를 단계 맨 앞에 둔다.
- 열 이름에 `${table}`을 넣으면 테이블마다 다른 열이 생기니, 열 이름은 고정 글로 적는다(값에는 써도 됨).

예(samples/demo_query.json):

| 테이블명 | 삭제 전 | 삭제 명령 | 삭제 후 |
|---|---|---|---|
| TB_A | 캡처 | 캡처 | 캡처 |

```
timesnap run 증적.json --tables tables.txt --excel D:\증적\truncate.xlsx
timesnap run 쿼리.side --setup 준비 --each 테이블 --tables tables.txt --excel D:\증적\truncate.xlsx
```

| 옵션 | 뜻 |
|---|---|
| 시나리오(.json) | '준비' 단계를 한 번, 그다음 테이블마다 '테이블마다' 단계. 준비가 실패하면 테이블 반복을 하지 않음 |
| `--setup 테스트` | .side: 처음 한 번 돌릴 테스트(접속·화면 이동). 여러 번 줄 수 있음 |
| `--each 테스트` | .side: 테이블마다 돌릴 테스트. 안에서 `${table}`로 테이블 이름을 씀 |
| `--tables` | 한 줄에 하나씩 적은 파일(빈 줄·`#` 뒤 무시), 또는 `TB_A,TB_B`처럼 쉼표 목록. 없으면 '테이블마다'를 한 번 돎 |
| `--excel` | 증적 엑셀. 없으면 만들고, 있으면 '증적' 시트 아래 줄에 더함(지우지 않음). 없으면 결과 폴더의 `<이름>_증적_<시각>.xlsx` |

- 테이블이 끝났을 때 아직 안 붙인 칸이 있으면(saveExcel이 없거나 실패·멈춤으로 못 갔을 때) `증적` 시트에 한 줄을 붙인다.
  실패로 멈춘 테이블은 그때까지 모은 칸만 차 있다.
- 증적 줄에는 excelText 글과 capture·snap으로 지정한 캡처만 붙는다. 실패 화면은 실행 기록 엑셀에만 남는다.
- 캡처는 가로 900픽셀, 세로는 엑셀 한 줄 최대 높이(약 537픽셀)에 맞춰 비율대로 줄인다.
- 테이블 하나가 끝날 때마다 저장한다. 엑셀에서 파일을 열어 두면 저장이 안 되므로 시작 전에 확인하고, 도중에 저장이 안 되면
  남은 테이블은 하지 않는다. 한 테이블이 실패해도 다음 테이블로 간다.
- 실행 기록 엑셀(모든 단계·캡처)은 따로 결과 폴더에 남는다.
- 시나리오 안 `settings`(테이블 목록·증적 엑셀 등)는 화면이 쓰는 값이다. 명령줄은 옵션으로 준 값만 쓴다.

### 4.1 예(samples/demo_query.json)

'준비'

| 명령 | 대상 | 값 |
|---|---|---|
| open | / | |
| setWindowSize | 1280x900 | |
| click | linkText=쿼리 콘솔 | |
| waitForElementVisible | id=sql | 5000 |

'테이블마다'(건수 → 비우기 → 건수, 각각 뒤에 캡처)

| 명령 | 대상 | 값 |
|---|---|---|
| excelText | 테이블명 | ${table} |
| type | id=sql | SELECT COUNT(*) FROM ${table} |
| click | id=run | |
| waitForElementPresent | css=#msg.done | 10000 |
| capture | id=sql & id=msg & id=grid | 삭제 전 |
| type | id=sql | TRUNCATE TABLE ${table} |
| click | id=run | |
| waitForElementPresent | css=#msg.done | 10000 |
| capture | id=sql & id=msg & id=grid | 삭제 명령 |
| type | id=sql | SELECT COUNT(*) FROM ${table} |
| click | id=run | |
| waitForElementPresent | css=#msg.done | 10000 |
| capture | id=sql & id=msg & id=grid | 삭제 후 |
| verifyText | css=#grid tbody td | 0 |
| saveExcel | | |

## 5. 녹화(화면)

화면의 '브라우저 열기'가 띄운 브라우저(엣지·크롬)에서 '녹화 시작'을 누르고 동작하면, 지금 탭('준비' 또는 '테이블마다')의
고른 단계 아래에 단계가 들어간다.

| 동작 | 단계 |
|---|---|
| 클릭(버튼·링크 안쪽 글자·아이콘을 눌러도 감싼 버튼으로) | click |
| 더블클릭 | doubleClick(바로 앞 클릭 둘은 지움) |
| 글 입력(칸을 떠날 때, Enter 전, 다른 곳 클릭 전) | type. 같은 칸을 다시 고치면 한 단계로. 코드 편집기는 보이는 글 전체, 비밀번호 칸은 `${password}` |
| 입력 칸에서 Enter, 어디서든 Ctrl·Cmd·Alt+Enter | sendKeys `${KEY_ENTER}`, `${KEY_CONTROL}${KEY_ENTER}` … |
| 목록 고르기·체크 상자·라디오 | select `label=…`, check·uncheck, click |
| 프레임 안 동작 | 그 앞에 selectFrame(필요하면 `relative=top`부터) |
| 새 창 | 연 클릭에 opensWindow(표에 `↗winN`), 그다음 selectWindow `handle=${winN}` |
| 창 닫기 | close(페이지가 스스로 닫은 창이면 빼고), selectWindow(돌아간 창) |
| 화면의 주소 이동·뒤로·앞으로·새로고침 | open(적은 그대로. www.a.com·localhost:8765처럼 http:// 없이 적으면 http://를 붙인 주소, /로 시작하면 시작 주소 기준)·goBack·goForward·refresh |
| 브라우저 주소창 입력·뒤로·앞으로·새로고침 | 같음. 단 클릭·Enter 뒤 3초 안의 페이지 이동은 그 동작 때문으로 보고 넣지 않음 |
| 캡처 고르기: 요소 | 마우스를 올린 요소에 파란 테두리, ↑ 상위 요소 ↓ 하위 요소, 누르면 capture |
| 캡처 고르기: 여러 요소 | 누를 때마다 더하거나 뺌(빨간 테두리), Enter 또는 '고르기 끝'이면 capture `표현 & 표현` |
| 캡처 고르기: 영역 | 끌어서 고름, capture `region=x,y,너비,높이` |
| 앞 단계 뒤 1초 넘게 걸린 동작('시간 자동', 기본 켬) | 그 앞에 pause, 값 = 걸린 밀리초(0.1초 단위, 설명 `n초 기다림(녹화)`). 입력은 치기 시작한 때까지, 화면의 주소 이동 뒤는 페이지가 다 뜬 뒤부터 잰다. 녹화를 켠 뒤 첫 동작 앞에는 넣지 않음 |
| '시간지연 넣기' 단추 | 초를 물어 고른 단계 아래에 pause(값 = 밀리초, 설명 `n초 기다림`) |
| '엑셀 글 넣기' 단추 | 열 이름(처음 `테이블명`)과 글(처음 `${table}`)을 물어 excelText |
| '엑셀 저장 넣기' 단추 | saveExcel(대상 비움 = `증적` 시트) |

찾기 표현 순서: id(자동 생성으로 보이는 id는 뒤로) → data-testid·aria-label·name·placeholder·title → 링크·버튼 글 → css 경로 →
xpath 위치. 첫 표현이 대상이고, 나머지는 편집 칸 '대상'의 목록에서 고를 수 있으며 실행 때 첫 표현이 없으면 차례로 본다.

녹화 뒤 할 일

1. 찾아 바꾸기로 녹화 때 쓴 테이블 이름을 `${table}`로 바꾼다.
2. 기다림을 살핀다. '시간 자동'이 넣은 pause는 녹화 때 사람이 기다린 시간이라 쿼리가 그보다 오래 걸리면 모자란다.
   쿼리 실행 클릭 뒤는 `waitForText`(결과 글에 값이 나올 때까지)나 `waitForElementPresent`(결과 영역이 새로 생길 때)로
   바꾸면 걸린 만큼만 기다린다. 너무 긴 pause(녹화 중 딴 일을 한 시간)는 줄이거나 지운다.
3. 증적 엑셀 칸을 정한다. '테이블마다' 맨 앞에 '엑셀 글 넣기'(테이블명 = `${table}`), 녹화된 capture의 값에 열 이름
   (예: 삭제 전·삭제 명령·삭제 후)을 적고, 끝에 '엑셀 저장 넣기'. 녹화된 capture는 값이 비어 있어 그대로 두면 `캡처 n` 칸이 된다.
4. '고른 단계 시험'으로 녹화 브라우저에서 몇 단계씩 돌려 본다(`${table}`은 목록의 첫 테이블). 시험 중 동작은 녹화되지 않는다.

녹화가 못 잡거나 틀릴 수 있는 것(편집으로 보완)

| 경우 | 보완 |
|---|---|
| 알림 창(alert·confirm)에서 누른 것 | webdriverChooseOkOnVisibleConfirmation 등을 넣음 |
| 창을 닫지 않고 다른 탭으로 옮겨 간 것 | selectWindow를 넣음 |
| 출처가 다른 iframe 안의 동작 | 단계를 직접 넣음 |
| 쿼리 편집기에 넣은 글이 다르게 잡힘(편집기마다 다름) | type 값을 고침 |
| 엣지에서 콘솔 기록을 못 읽을 때: 다른 출처로 넘어가는 클릭, 누르자마자 닫히는 창의 클릭 | 빠진 click을 넣음 |

## 6. 시나리오 파일(.json)

```json
{"format": "ig-timesnap/1", "name": "이름", "url": "시작 주소(상대 주소의 기준)",
 "setup": [단계], "each": [단계],
 "settings": {"tables": "한 줄에 하나", "excel": "", "browser": "edge", "driver": "", "timeout": 10, "profile": true}}
```

단계는 .side 명령과 같은 모양: `{"command", "target", "value", "comment", "targets", "opensWindow", "windowHandleName", "windowTimeout"}`.
`.side`는 화면의 '열기'로 가져와(준비·테이블마다 테스트를 고름) 시나리오로 저장한다.
