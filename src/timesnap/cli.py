# 수정일시: 2026-12-08 09:36
"""명령줄. timesnap run <파일.side> …, timesnap list <파일.side>.

실행 파일(.exe) 위에 .side 파일을 끌어다 놓으면 기본값(엣지, 캡처 all)으로 run과 같게 돈다.
끝나면 결과 폴더(캡처 PNG와 엑셀)를 알려 준다. 모든 테스트가 성공이면 0, 실패가 있으면 1, 입력·준비 오류는 2로 끝난다.

테이블 반복(--tables): --setup 테스트를 한 번 돌린 뒤(접속·화면 이동), 테이블마다 --each 테스트를 ${table}에 테이블
이름을 넣어 돌리고, 그 테이블에서 찍은 snap 캡처를 증적 엑셀(--excel)의 테이블 시트 하나에 붙여 바로 저장한다.
준비 테스트가 실패하면 테이블 반복을 하지 않는다. 한 테이블이 실패해도 다음 테이블로 간다.
"""
from __future__ import annotations

import argparse
import sys
from datetime import datetime
from pathlib import Path

from timesnap import __version__, report, side
from timesnap.capture import parse_snap
from timesnap.runner import CAPTURE_MODES, FAIL, PASS, SKIP, Runner, TestResult

EPILOG = """예:
  timesnap run 로그인.side
  timesnap run 업무.side --suite 일상점검 --browser chrome --capture snap
  timesnap run 업무.side --test 조회 --test 등록 --out D:\\증적 --driver C:\\tools\\msedgedriver.exe
  timesnap run 쿼리.side --setup 준비 --each 테이블 --tables tables.txt --excel D:\\증적\\truncate.xlsx
  timesnap list 업무.side

캡처 지정(셀레늄 IDE에서 echo 명령의 대상, 또는 아무 명령의 설명(comment)에 적음):
  snap                     보이는 화면
  snap page                페이지 전체
  snap css=table.result    그 노드만(화면보다 큰 표도 한 장, 크롬·엣지)
  snap css=#msg & css=#grid  여러 노드를 감싸는 영역 한 장
  snap region=0,200,800,400  페이지 좌표 영역(x,y,너비,높이)
"""


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="timesnap", description="셀레늄 IDE로 녹화한 .side를 실행하며 화면을 캡처해 엑셀로 저장",
                                     epilog=EPILOG, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--version", action="version", version=f"ig-timesnap {__version__}")
    sub = parser.add_subparsers(dest="action", required=True)
    run = sub.add_parser("run", help=".side 실행, 캡처, 엑셀 저장", epilog=EPILOG,
                         formatter_class=argparse.RawDescriptionHelpFormatter)
    run.add_argument("side", help="셀레늄 IDE 프로젝트 파일(.side)")
    run.add_argument("--suite", help="돌릴 묶음(suite) 이름. 없으면 모든 테스트")
    run.add_argument("--test", action="append", help="돌릴 테스트 이름(여러 번 줄 수 있음). --suite보다 먼저")
    run.add_argument("--tables", help="테이블 반복: 쉼표로 이은 테이블 이름, 또는 한 줄에 하나씩 적은 파일(# 뒤는 설명)")
    run.add_argument("--setup", action="append", help="테이블 반복 전에 한 번 돌릴 테스트(여러 번 줄 수 있음). 예: 접속·화면 이동")
    run.add_argument("--each", action="append", help="테이블마다 돌릴 테스트(여러 번 줄 수 있음). 테스트 안에서 ${table}로 테이블 이름을 씀")
    run.add_argument("--excel", help="증적 엑셀. 없으면 만들고 있으면 테이블 시트를 더함(기본 결과 폴더의 <프로젝트>_증적.xlsx)")
    run.add_argument("--browser", choices=("edge", "chrome"), default="edge", help="브라우저(기본 edge)")
    run.add_argument("--driver", help="드라이버 실행 파일 경로(msedgedriver.exe·chromedriver.exe)")
    run.add_argument("--headless", action="store_true", help="브라우저 창을 띄우지 않고 실행")
    run.add_argument("--window", help="창 크기 예: 1920x1080")
    run.add_argument("--base-url", help="상대 주소의 기준. 없으면 .side의 url")
    run.add_argument("--capture", choices=CAPTURE_MODES,
                     help="all = 단계마다 + snap, snap = snap 지정과 실패 단계만, none = 캡처 안 함"
                          "(기본 all, 테이블 반복은 snap)")
    run.add_argument("--timeout", type=float, default=10.0, help="요소를 기다리는 최대 초(기본 10)")
    run.add_argument("--out", help="결과 폴더. 없으면 지금 폴더에 timesnap_<프로젝트>_<시각>")
    lister = sub.add_parser("list", help=".side의 묶음·테스트 목록")
    lister.add_argument("side")
    return parser


def _list(args) -> int:
    project = side.load(args.side)
    print(f"프로젝트 {project.name}  기준 주소 {project.url or '(없음)'}")
    for test in project.tests:
        enabled = [c for c in test.commands if c.enabled]
        snaps = sum(1 for c in enabled if (c.name == "echo" and parse_snap(c.target)) or parse_snap(c.comment))
        print(f"  테스트 {test.name}: 명령 {len(enabled)}개, snap {snaps}개")
    for name, ids in project.suites.items():
        names = [t.name for t in project.tests if t.id in ids]
        print(f"  묶음 {name}: {', '.join(names) or '(비어 있음)'}")
    return 0


def _tables(text: str) -> list[str]:
    """쉼표 목록이나 파일(한 줄에 하나, 빈 줄과 # 뒤는 무시)에서 테이블 이름."""
    path = Path(text)
    if path.is_file():
        lines = path.read_text(encoding="utf-8-sig").splitlines()
        names = [line.split("#", 1)[0].strip() for line in lines]
    else:
        names = [part.strip() for part in text.split(",")]
    return [name for name in names if name]


def _check_writable(path: Path) -> None:
    """엑셀에서 열어 둔 파일은 저장이 안 되므로 시작 전에 확인한다(테이블을 비운 뒤 저장 실패를 막음)."""
    if path.exists():
        try:
            with open(path, "r+b"):
                pass
        except PermissionError:
            raise ValueError(f"증적 엑셀을 쓸 수 없음(엑셀에서 열려 있으면 닫으세요): {path}") from None


def _run_tables(runner: Runner, setup, each, tables: list[str], excel: Path) -> list[TestResult]:
    results: list[TestResult] = []
    no, variables = 0, {}
    for test in setup:
        no += 1
        result = runner.run_test(no, test, variables)
        results.append(result)
        variables = dict(runner.vars)
        if result.status == FAIL:
            print(f"[오류] 준비 테스트 {test.name} 실패로 테이블 반복을 하지 않음", file=sys.stderr)
            return results
    for index, table in enumerate(tables, 1):
        print(f"[테이블 {index}/{len(tables)}] {table}")
        table_results = []
        for test in each:
            no += 1
            table_results.append(runner.run_test(no, test, {**variables, "table": table}, table))
        results.extend(table_results)
        try:
            sheet = report.append_evidence(excel, table, table_results)
        except PermissionError:
            print(f"[오류] 증적 엑셀 저장 실패(엑셀에서 열려 있으면 닫으세요): {excel}. 남은 테이블은 하지 않음",
                  file=sys.stderr)
            return results
        status = FAIL if any(r.status == FAIL for r in table_results) else PASS
        print(f"  {status} {table} → 증적 시트 {sheet}")
    return results


def _run(args) -> int:
    from timesnap import driver as drivers

    project = side.load(args.side)
    table_mode = bool(args.tables)
    if table_mode:
        if not args.each:
            raise ValueError("--tables에는 --each(테이블마다 돌릴 테스트)가 필요함")
        setup = side.select_tests(project, names=args.setup) if args.setup else []
        each = side.select_tests(project, names=args.each)
        tables = _tables(args.tables)
        if not tables:
            raise ValueError(f"테이블 목록이 비어 있음: {args.tables}")
        tests = setup + each
    else:
        if args.setup or args.each or args.excel:
            raise ValueError("--setup·--each·--excel은 --tables와 함께 씀")
        tests = side.select_tests(project, args.suite, args.test)
    if not tests:
        print("[오류] 돌릴 테스트가 없음", file=sys.stderr)
        return 2
    capture_mode = args.capture or ("snap" if table_mode else "all")
    started = datetime.now()
    out_dir = Path(args.out) if args.out else Path.cwd() / f"timesnap_{project.name}_{started:%Y%m%d_%H%M%S}"
    excel = None
    if table_mode:
        excel = Path(args.excel).resolve() if args.excel else report.default_path(out_dir, project.name + "_증적", started)
        _check_writable(excel)
        print(f"ig-timesnap {__version__}  프로젝트 {project.name}  테이블 {len(tables)}개  준비 {len(setup)}개"
              f"  테이블마다 {len(each)}개  브라우저 {args.browser}  캡처 {capture_mode}")
    else:
        print(f"ig-timesnap {__version__}  프로젝트 {project.name}  테스트 {len(tests)}개  브라우저 {args.browser}"
              f"  캡처 {capture_mode}")
    try:
        web, driver_used = drivers.create(args.browser, args.driver, args.headless, args.window)
    except Exception as exc:
        print(f"[오류] 브라우저를 띄우지 못함: {type(exc).__name__}: {exc}", file=sys.stderr)
        print("       브라우저 버전에 맞는 드라이버를 --driver로 주거나 실행 파일 옆에 두세요", file=sys.stderr)
        return 2
    runner = Runner(web, args.base_url or project.url, out_dir, capture_mode, args.timeout)
    try:
        results = _run_tables(runner, setup, each, tables, excel) if table_mode else runner.run(tests)
    finally:
        web.quit()
    ended = datetime.now()
    info = [("프로젝트", project.name), (".side 파일", str(Path(args.side).resolve())), ("기준 주소", args.base_url or project.url),
            ("브라우저", f"{args.browser}{' (headless)' if args.headless else ''}"), ("드라이버", driver_used),
            ("캡처 모드", capture_mode), ("시작", f"{started:%Y-%m-%d %H:%M:%S}"), ("끝", f"{ended:%Y-%m-%d %H:%M:%S}")]
    if table_mode:
        info += [("테이블", ", ".join(tables)), ("증적 엑셀", str(excel))]
    xlsx = report.write(report.default_path(out_dir, project.name, started), project.name, results, info)
    failed = [r for r in results if r.status == FAIL]
    for r in results:
        print(f"  {r.status:<4} {r.name}  (성공 {r.count(PASS)}, 실패 {r.count(FAIL)}, 건너뜀 {r.count(SKIP)})")
    if excel is not None:
        print(f"증적 엑셀 {excel}")
    print(f"실행 기록 엑셀 {xlsx}")
    print(f"캡처 {out_dir / 'screenshots'}")
    return 1 if failed else 0


def main(argv: list[str] | None = None) -> int:
    argv = list(sys.argv[1:] if argv is None else argv)
    frozen = getattr(sys, "frozen", False)
    dropped = len(argv) == 1 and argv[0].lower().endswith(".side")
    if dropped:                                     # 실행 파일 위에 .side를 끌어다 놓은 경우
        argv = ["run", argv[0]]
    if frozen and not argv:
        _parser().print_help()
        input("\nEnter 키를 누르면 닫힙니다")
        return 2
    args = _parser().parse_args(argv)
    try:
        code = _list(args) if args.action == "list" else _run(args)
    except (ValueError, FileNotFoundError) as exc:
        print(f"[오류] {exc}", file=sys.stderr)
        code = 2
    if frozen and dropped:
        input("\nEnter 키를 누르면 닫힙니다")
    return code
