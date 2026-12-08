# 수정일시: 2026-12-08 16:55
"""명령줄과 실행 흐름. 화면(gui.py)도 실행은 여기 execute를 쓴다.

  timesnap                         화면(녹화·편집·실행)
  timesnap gui [파일]              화면, 파일(.json 시나리오·.side)을 연 채로
  timesnap run <파일> …            실행
  timesnap list <파일.side>        테스트·묶음 목록
실행 파일 위에 .json·.side를 끌어다 놓으면 그 파일을 연 화면이 뜬다.

실행 흐름
- 시나리오(.json): 준비 단계를 한 번, 그다음 테이블마다 '테이블마다' 단계를 ${table}에 테이블 이름을 넣어 돈다.
  테이블 목록(--tables)이 없으면 '테이블마다' 단계를 한 번 돈다.
- .side + --tables: --setup 테스트를 한 번, 테이블마다 --each 테스트.
- .side만: 고른 테스트(--suite, --test, 없으면 전부)를 차례로.
- excelText 글과 capture 캡처는 모아 두었다가 saveExcel 단계에서 증적 엑셀 한 줄로 붙인다(칸은 열 이름으로 찾음).
  테이블이 끝났을 때 아직 안 붙인 칸이 있으면 '증적' 시트에 한 줄을 붙인다(saveExcel 단계가 없을 때, 실패·멈춤으로 못 갔을 때).
- 준비 단계가 실패하면 테이블 반복을 하지 않는다. 한 테이블이 실패해도 다음 테이블로 간다.
- ${password}: 녹화 때 비밀번호 칸은 값 대신 ${password}로 남는다. 실행할 때 화면에서 묻거나 TIMESNAP_PASSWORD 환경변수로 준다.
끝 코드: 모두 성공 0, 실패·멈춤이 있으면 1, 입력·준비 오류 2.
"""
from __future__ import annotations

import argparse
import os
import sys
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

from timesnap import VERSION_LABEL, report, scenario, side
from timesnap.capture import parse_snap
from timesnap.runner import CAPTURE_MODES, FAIL, PASS, SKIP, STOP, Runner, TestResult, overall

EPILOG = """예:
  timesnap                                             화면
  timesnap run 증적.json --tables tables.txt --excel D:\\증적\\truncate.xlsx
  timesnap run 업무.side --suite 일상점검 --browser chrome --capture snap
  timesnap run 쿼리.side --setup 준비 --each 테이블 --tables tables.txt
  timesnap list 업무.side

테이블 목록 파일: 한 줄에 테이블 하나(빈 줄과 # 뒤는 무시). 쉼표로 이어 바로 줘도 됨(--tables TB_A,TB_B).
캡처 지정: capture 단계(대상 = 찾기 표현, 여러 개는 ' & '로, page, region=x,y,너비,높이, 빈 칸은 보이는 화면),
           또는 echo 대상·명령 설명에 'snap …'
"""


@dataclass
class Outcome:
    code: int
    out_dir: Path | None = None
    excel: Path | None = None
    log_xlsx: Path | None = None
    stopped: bool = False


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="timesnap", description="웹 화면 절차를 녹화·실행하며 부분 캡처를 엑셀에 저장",
                                     epilog=EPILOG, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--version", action="version", version=f"ig-timesnap {VERSION_LABEL}")
    sub = parser.add_subparsers(dest="action", required=True)
    gui = sub.add_parser("gui", help="화면(녹화·편집·실행)")
    gui.add_argument("file", nargs="?", help="열 시나리오(.json) 또는 .side")
    run = sub.add_parser("run", help="실행, 캡처, 엑셀 저장", epilog=EPILOG,
                         formatter_class=argparse.RawDescriptionHelpFormatter)
    run.add_argument("side", metavar="file", help="시나리오(.json) 또는 셀레늄 IDE 프로젝트(.side)")
    run.add_argument("--tables", help="테이블 목록 파일(한 줄에 하나) 또는 쉼표로 이은 이름")
    run.add_argument("--excel", help="증적 엑셀. 없으면 만들고 있으면 아래 줄에 더함(기본 결과 폴더의 <이름>_증적_<시각>.xlsx)")
    run.add_argument("--suite", help=".side: 돌릴 묶음(suite) 이름")
    run.add_argument("--test", action="append", help=".side: 돌릴 테스트 이름(여러 번 줄 수 있음)")
    run.add_argument("--setup", action="append", help=".side + --tables: 처음 한 번 돌릴 테스트")
    run.add_argument("--each", action="append", help=".side + --tables: 테이블마다 돌릴 테스트(${table})")
    run.add_argument("--browser", choices=("edge", "chrome"), default="edge", help="브라우저(기본 edge)")
    run.add_argument("--driver", help="드라이버 실행 파일 경로(msedgedriver.exe·chromedriver.exe)")
    run.add_argument("--profile", help="브라우저 프로필 폴더(로그인 유지). 'default'면 사용자 폴더의 .ig-timesnap 아래")
    run.add_argument("--headless", action="store_true", help="브라우저 창을 띄우지 않고 실행")
    run.add_argument("--window", help="창 크기 예: 1920x1080")
    run.add_argument("--base-url", help="상대 주소의 기준. 없으면 파일의 url")
    run.add_argument("--capture", choices=CAPTURE_MODES,
                     help="all = 단계마다 + 캡처 지정, snap = 캡처 지정과 실패 단계만, none = 캡처 안 함"
                          "(기본: .side만 all, 그 밖 snap)")
    run.add_argument("--timeout", type=float, default=10.0, help="요소·글을 기다리는 최대 초(기본 10)")
    run.add_argument("--out", help="결과 폴더. 없으면 지금 폴더에 timesnap_<이름>_<시각>")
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


def parse_tables(text: str) -> list[str]:
    """한 줄에 하나(쉼표로 여럿도 됨), 빈 줄과 # 뒤는 무시."""
    names = []
    for line in text.splitlines():
        names += [part.strip() for part in line.split("#", 1)[0].split(",")]
    return [name for name in names if name]


def _tables(arg: str) -> list[str]:
    path = Path(arg)
    return parse_tables(path.read_text(encoding="utf-8-sig") if path.is_file() else arg)


def _check_writable(path: Path) -> None:
    """엑셀에서 열어 둔 파일은 저장이 안 되므로 시작 전에 확인한다(테이블을 비운 뒤 저장 실패를 막음)."""
    if path.exists():
        try:
            with open(path, "r+b"):
                pass
        except PermissionError:
            raise ValueError(f"증적 엑셀을 쓸 수 없음(엑셀에서 열려 있으면 닫으세요): {path}") from None


def _flush(runner: Runner) -> int | None:
    if not runner.pending or runner.excel_path is None:
        runner.pending = []
        return None
    return runner.save_evidence()


def _run_items(runner: Runner, setup, each, items: list[dict], variables: dict, log) -> list[TestResult]:
    results: list[TestResult] = []
    no = 0
    setup_results = []
    for test in setup:
        if runner.stop_requested:
            break
        no += 1
        result = runner.run_test(no, test, variables)
        setup_results.append(result)
        variables = dict(runner.vars)
        if result.status == FAIL:
            break
    results += setup_results
    try:
        _flush(runner)
    except PermissionError:
        log(f"[오류] 증적 엑셀 저장 실패(엑셀에서 열려 있으면 닫으세요): {runner.excel_path}")
        return results
    if setup_results and overall(setup_results) == FAIL:
        log("[오류] 준비 단계 실패로 테이블 반복을 하지 않음")
        return results
    for index, item in enumerate(items, 1):
        if runner.stop_requested:
            log(f"멈춤: 남은 테이블 {len(items) - index + 1}개는 하지 않음")
            break
        label = item.get("table") or ""
        log(f"[테이블 {index}/{len(items)}] {label or '(테이블 없음)'}")
        item_results = []
        for test in each:
            if runner.stop_requested:
                break
            no += 1
            item_results.append(runner.run_test(no, test, {**variables, **item}, label or None))
        results += item_results
        try:
            row = _flush(runner)
        except PermissionError:
            log(f"[오류] 증적 엑셀 저장 실패(엑셀에서 열려 있으면 닫으세요): {runner.excel_path}. 남은 테이블은 하지 않음")
            break
        log(f"  {overall(item_results)} {label}{f' → 증적 {row}행' if row else ''}")
    return results


def execute(args, log=print, on_runner=None, live: "scenario.Scenario | None" = None) -> Outcome:
    """실행 하나. log는 진행 기록을 받을 함수, on_runner는 만든 Runner를 받을 함수(화면의 멈춤 단추용).
    live는 화면이 넘기는 시나리오: 파일을 다시 읽지 않고 화면의 단계 목록을 그대로 써서 실행 중 고친 것이 반영된다."""
    from timesnap import driver as drivers

    variables = {}
    password = getattr(args, "password", None) or os.environ.get("TIMESNAP_PASSWORD")
    if password:
        variables["password"] = password
    if isinstance(args.tables, (list, tuple)):                  # 화면은 목록으로 준다
        tables = [str(t) for t in args.tables]
    else:
        tables = _tables(args.tables) if args.tables else []
    if live is not None or scenario.is_scenario(args.side):
        sc = live or scenario.load(args.side)
        name, url = sc.name, sc.url
        setup = [sc.setup_test()] if any(c.enabled for c in sc.setup) else []
        each = [sc.each_test()] if any(c.enabled for c in sc.each) else []
        if not setup and not each:
            raise ValueError(f"시나리오에 단계가 없음: {args.side}")
        items, tests = [{"table": t} for t in tables] or [{}], []
    else:
        project = side.load(args.side)
        name, url = project.name, project.url
        if tables:
            if not args.each:
                raise ValueError("--tables에는 --each(테이블마다 돌릴 테스트)가 필요함")
            setup = side.select_tests(project, names=args.setup) if args.setup else []
            each = side.select_tests(project, names=args.each)
            items, tests = [{"table": t} for t in tables], []
        else:
            if args.setup or args.each:
                raise ValueError("--setup·--each는 --tables와 함께 씀")
            setup, each, items = [], [], []
            tests = side.select_tests(project, args.suite, args.test)
            if not tests:
                raise ValueError("돌릴 테스트가 없음")
    item_mode = bool(items)
    capture_mode = args.capture or ("snap" if item_mode else "all")
    started = datetime.now()
    out_dir = Path(args.out) if args.out else Path.cwd() / f"timesnap_{name}_{started:%Y%m%d_%H%M%S}"
    excel = Path(args.excel).resolve() if args.excel else (
        report.default_path(out_dir, name + "_증적", started) if item_mode else None)
    if excel is not None:
        _check_writable(excel)
    if item_mode:
        log(f"ig-timesnap {VERSION_LABEL}  {name}  테이블 {len(tables) or '없음'}  브라우저 {args.browser}  캡처 {capture_mode}")
    else:
        log(f"ig-timesnap {VERSION_LABEL}  {name}  테스트 {len(tests)}개  브라우저 {args.browser}  캡처 {capture_mode}")
    profile = drivers.default_profile(args.browser) if args.profile == "default" else args.profile
    try:
        web, driver_used = drivers.create(args.browser, args.driver, args.headless, args.window, profile)
    except Exception as exc:
        log(f"[오류] 브라우저를 띄우지 못함: {type(exc).__name__}: {exc}")
        log("       브라우저 버전에 맞는 드라이버를 지정하거나 실행 파일 옆에 두세요. 같은 프로필 브라우저가 열려 있으면 닫으세요")
        return Outcome(2)
    log(f"브라우저 버전 {web.capabilities.get('browserVersion', '?')}  드라이버 {driver_used}")
    runner = Runner(web, args.base_url or url, out_dir, capture_mode, args.timeout, log=log, excel_path=excel)
    if on_runner:
        on_runner(runner)
    try:
        results = _run_items(runner, setup, each, items, variables, log) if item_mode else runner.run(tests)
    finally:
        try:
            web.quit()
        except Exception:
            pass
    ended = datetime.now()
    info = [("이름", name), ("파일", str(Path(args.side).resolve())), ("기준 주소", args.base_url or url),
            ("브라우저", f"{args.browser}{' (headless)' if args.headless else ''}"), ("드라이버", driver_used),
            ("캡처 모드", capture_mode), ("시작", f"{started:%Y-%m-%d %H:%M:%S}"), ("끝", f"{ended:%Y-%m-%d %H:%M:%S}")]
    if item_mode:
        info += [("테이블", ", ".join(tables) or "(없음)"), ("증적 엑셀", str(excel))]
    log_xlsx = report.write(report.default_path(out_dir, name, started), name, results, info)
    for r in results:
        log(f"  {r.status:<4} {r.name}  (성공 {r.count(PASS)}, 실패 {r.count(FAIL)}, 건너뜀 {r.count(SKIP)})")
    if excel is not None and excel.exists():
        log(f"증적 엑셀 {excel}")
    log(f"실행 기록 엑셀 {log_xlsx}")
    log(f"캡처 {out_dir / 'screenshots'}")
    status = overall(results) if results else FAIL
    if runner.stop_requested:
        log("멈춤 요청으로 중간에 멈춤")
    return Outcome(1 if status in (FAIL, STOP) or runner.stop_requested else 0, out_dir,
                   excel if excel is not None and excel.exists() else None, log_xlsx, runner.stop_requested)


def _gui(path: str | None) -> int:
    try:
        from timesnap import gui
    except ImportError as exc:
        print(f"[오류] 화면을 띄울 수 없음({exc}). 명령줄로 쓰세요: timesnap -h", file=sys.stderr)
        return 2
    return gui.main(path)


def _utf8_when_redirected() -> None:
    """Windows에서 출력을 파일·파이프로 돌리면 기본 인코딩(cp949·cp1252)에 없는 글자로 멈추지 않게 UTF-8로 쓴다."""
    if sys.platform != "win32":
        return
    for stream in (sys.stdout, sys.stderr):
        if stream is not None and hasattr(stream, "reconfigure") and not stream.isatty():
            stream.reconfigure(encoding="utf-8", errors="replace")


def main(argv: list[str] | None = None) -> int:
    _utf8_when_redirected()
    argv = list(sys.argv[1:] if argv is None else argv)
    if not argv or (len(argv) == 1 and argv[0].lower().endswith((".side", ".json"))):
        return _gui(argv[0] if argv else None)        # 더블클릭, 파일 끌어다 놓기
    args = _parser().parse_args(argv)
    try:
        if args.action == "gui":
            return _gui(args.file)
        if args.action == "list":
            return _list(args)
        return execute(args).code
    except (ValueError, FileNotFoundError) as exc:
        print(f"[오류] {exc}", file=sys.stderr)
        return 2
