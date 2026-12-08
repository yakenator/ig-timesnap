# 수정일시: 2026-12-08 09:36
"""셀레늄 IDE 명령 실행기. 테스트마다 명령을 차례로 실행하고 단계마다 화면을 캡처한다.

- 실패 처리는 셀레늄 IDE와 같다. assert*나 일반 명령이 실패하면 그 테스트를 멈추고 다음 테스트로 간다. verify*는 실패로
  적고 계속한다. 지원하지 않는 명령은 SKIP으로 적고 계속한다(지원 명령은 docs/COMMANDS.md).
- 캡처 모드(capture): all = 단계마다 보이는 화면 + snap 지정, snap = snap 지정과 실패 단계만, none = 캡처하지 않음.
- snap 지정(capture.py): echo 대상이 'snap …'이면 그 단계가 캡처 단계다. 명령 설명(comment)이 'snap …'이면 그 명령
  다음에 캡처한다. echo의 값(value)은 캡처 설명으로 엑셀에 적는다.
- 변수: store* 명령이 담은 값을 ${이름}으로 쓴다. sendKeys·type 값의 ${KEY_ENTER} 같은 키 이름은 키로 바꾼다.
  테이블 반복(cli --each·--tables)에서는 테스트를 시작할 때 ${table}에 테이블 이름을 넣는다.
- type은 칸을 비우고(clear, 그다음 전체 선택 후 지우기) 입력한다. 쿼리 편집기(코드 편집기)처럼 clear가 안 먹는 칸도 비워진다.
"""
from __future__ import annotations

import re
import sys
import time
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from urllib.parse import urljoin

from selenium.common.exceptions import NoAlertPresentException, TimeoutException
from selenium.webdriver.common.action_chains import ActionChains
from selenium.webdriver.common.keys import Keys
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.support.ui import Select, WebDriverWait

from timesnap import capture, locator
from timesnap.side import Command, Test

PASS, FAIL, SKIP = "PASS", "FAIL", "SKIP"
CAPTURE_MODES = ("all", "snap", "none")
VAR = re.compile(r"\$\{([^}]+)\}")


class Unsupported(Exception):
    """지원하지 않는 명령."""


class CheckFailed(AssertionError):
    """assert·verify 값이 다름."""


@dataclass
class Shot:
    path: Path
    label: str


@dataclass
class StepResult:
    no: int
    command: str
    target: str
    value: str
    status: str
    message: str
    at: datetime
    seconds: float
    shots: list[Shot] = field(default_factory=list)


@dataclass
class TestResult:
    no: int
    name: str
    started: datetime
    ended: datetime | None = None
    steps: list[StepResult] = field(default_factory=list)

    @property
    def status(self) -> str:
        return FAIL if any(s.status == FAIL for s in self.steps) else PASS

    def count(self, status: str) -> int:
        return sum(1 for s in self.steps if s.status == status)


def _safe(text: str, limit: int = 40) -> str:
    return re.sub(r'[\\/:*?"<>|\s]+', "_", text).strip("_")[:limit] or "x"


class Runner:
    def __init__(self, driver, base_url: str, out_dir: Path, capture_mode: str = "all", timeout: float = 10.0,
                 log=print):
        if capture_mode not in CAPTURE_MODES:
            raise ValueError(f"캡처 모드는 {', '.join(CAPTURE_MODES)} 중 하나여야 함: {capture_mode!r}")
        self.driver, self.base_url, self.out_dir = driver, base_url, Path(out_dir)
        self.capture_mode, self.timeout, self.log = capture_mode, timeout, log
        self.vars: dict[str, str] = {}

    # ---------- 실행 ----------
    def run(self, tests: list[Test]) -> list[TestResult]:
        return [self.run_test(no, test) for no, test in enumerate(tests, 1)]

    def run_test(self, no: int, test: Test, variables: dict[str, str] | None = None,
                 label: str | None = None) -> TestResult:
        """테스트 하나. variables는 시작할 때 넣을 변수(테이블 반복의 table), label은 결과 이름 뒤에 붙일 글."""
        self.vars = dict(variables or {})
        name = f"{test.name} [{label}]" if label else test.name
        result = TestResult(no=no, name=name, started=datetime.now())
        shot_dir = self.out_dir / "screenshots" / f"{no:02d}_{_safe(name)}"
        self.log(f"[테스트 {no}] {name}")
        step_no = 0
        for cmd in test.commands:
            if not cmd.enabled:
                continue
            step_no += 1
            started, at = time.monotonic(), datetime.now()
            status, message, stop = PASS, "", False
            target, value = self._sub(cmd.target), self._sub(cmd.value)
            snap = capture.parse_snap(target) if cmd.name == "echo" else None
            try:
                message = self._execute(cmd, target, value, snap) or ""
            except Unsupported as exc:
                status, message = SKIP, str(exc)
            except Exception as exc:                                  # 단계 실패는 기록하고 정해진 대로 이어 간다
                status, message = FAIL, f"{type(exc).__name__}: {str(exc).strip().splitlines()[0] if str(exc).strip() else ''}"
                stop = not cmd.name.startswith("verify")
            step = StepResult(no=step_no, command=cmd.name, target=cmd.target, value=cmd.value, status=status,
                              message=message, at=at, seconds=round(time.monotonic() - started, 3))
            step.shots = self._shots(cmd, step, snap, shot_dir, value)
            result.steps.append(step)
            self.log(f"  {step_no:>3} {status:<4} {cmd.name} {cmd.target} {('- ' + message) if message else ''}".rstrip())
            if stop:
                self.log(f"  실패로 이 테스트를 멈춤({cmd.name})")
                break
        result.ended = datetime.now()
        return result

    # ---------- 캡처 ----------
    def _shots(self, cmd: Command, step: StepResult, snap, shot_dir: Path, value: str) -> list[Shot]:
        if self.capture_mode == "none":
            return []
        specs = []
        if snap is not None and step.status == PASS:
            specs.append((snap, value or snap.label))
        elif self.capture_mode == "all" or step.status == FAIL:
            specs.append((capture.SnapSpec("viewport"), "실패 화면" if step.status == FAIL else "보이는 화면"))
        comment_snap = capture.parse_snap(cmd.comment) if step.status == PASS else None
        if comment_snap is not None:
            specs.append((comment_snap, comment_snap.label))
        shots = []
        for index, (spec, label) in enumerate(specs, 1):
            try:
                png = self._take(spec)
            except Exception as exc:
                step.message = (step.message + " / " if step.message else "") + f"캡처 실패({spec.label}): {exc}"
                continue
            shot_dir.mkdir(parents=True, exist_ok=True)
            path = shot_dir / f"{step.no:03d}_{_safe(cmd.name, 20)}{'' if index == 1 else f'_{index}'}.png"
            path.write_bytes(png)
            shots.append(Shot(path=path, label=label))
        return shots

    def _take(self, spec: capture.SnapSpec) -> bytes:
        if spec.kind == "page":
            return capture.page(self.driver)
        if spec.kind == "element":
            return capture.elements(self.driver, [self._find(part) for part in spec.locators])
        if spec.kind == "region":
            return capture.region(self.driver, spec.target)
        return capture.viewport(self.driver)

    # ---------- 도우미 ----------
    def _sub(self, text: str) -> str:
        return VAR.sub(lambda m: str(self.vars.get(m.group(1), m.group(0))), text or "")

    @staticmethod
    def _keys(text: str) -> str:
        def key(m):
            name = m.group(1)
            if name.startswith("KEY_") and hasattr(Keys, name[4:]):
                return getattr(Keys, name[4:])
            return m.group(0)
        return VAR.sub(key, text)

    def _wait(self, seconds: float | None = None) -> WebDriverWait:
        return WebDriverWait(self.driver, self.timeout if seconds is None else seconds)

    def _find(self, target: str, alternatives: list[str] | None = None, clickable: bool = False):
        """찾기 표현으로 요소를 찾는다. 첫 표현을 timeout까지 기다리고, 없으면 녹화 때 함께 남은 다른 표현을 바로 본다."""
        by, value = locator.parse(target)
        condition = EC.element_to_be_clickable if clickable else EC.presence_of_element_located
        try:
            return self._wait().until(condition((by, value)))
        except TimeoutException:
            for alt in alternatives or []:
                if alt == target:
                    continue
                found = self.driver.find_elements(*locator.parse(alt))
                if found:
                    return found[0]
        raise TimeoutException(f"요소를 찾지 못함: {target}")

    def _url(self, target: str) -> str:
        if re.match(r"^[a-zA-Z][a-zA-Z0-9+.-]*:", target):
            return target
        if not self.base_url:
            raise ValueError(f"상대 주소 {target}인데 기준 주소(.side url 또는 --base-url)가 없음")
        return urljoin(self.base_url.rstrip("/") + "/", target.lstrip("/"))

    def _check(self, actual, expected, what: str) -> str:
        if actual != expected:
            raise CheckFailed(f"{what}: 기대 {expected!r}, 실제 {actual!r}")
        return f"{what} = {actual!r}"

    # ---------- 명령 ----------
    def _execute(self, cmd: Command, target: str, value: str, snap) -> str | None:
        if cmd.name == "echo":
            return snap.label if snap is not None else target
        handler = COMMANDS.get(cmd.name)
        if handler is None:
            raise Unsupported(f"지원하지 않는 명령: {cmd.name}")
        before = set(self.driver.window_handles) if cmd.opens_window else set()
        message = handler(self, cmd, target, value)
        if cmd.opens_window and cmd.window_handle_name:
            deadline = time.monotonic() + max(cmd.window_timeout_ms, 1000) / 1000
            while time.monotonic() < deadline:
                new = [h for h in self.driver.window_handles if h not in before]
                if new:
                    self.vars[cmd.window_handle_name] = new[0]
                    break
                time.sleep(0.1)
            else:
                raise TimeoutException(f"새 창이 열리지 않음({cmd.window_timeout_ms}ms)")
        return message

    def c_open(self, cmd, target, value):
        self.driver.get(self._url(target))

    def c_set_window_size(self, cmd, target, value):
        width, _, height = target.lower().partition("x")
        self.driver.set_window_size(int(width), int(height))

    def c_click(self, cmd, target, value):
        self._find(target, cmd.targets, clickable=True).click()

    def c_double_click(self, cmd, target, value):
        ActionChains(self.driver).double_click(self._find(target, cmd.targets, clickable=True)).perform()

    def c_mouse_over(self, cmd, target, value):
        ActionChains(self.driver).move_to_element(self._find(target, cmd.targets)).perform()

    def c_type(self, cmd, target, value):
        element = self._find(target, cmd.targets)
        try:
            element.clear()
        except Exception:                       # 코드 편집기 등 clear를 받지 않는 칸
            pass
        select_all = (Keys.COMMAND if sys.platform == "darwin" else Keys.CONTROL) + "a"
        element.send_keys(select_all, Keys.DELETE)     # clear가 안 먹는 편집기도 비운다(빈 칸이면 아무 일 없음)
        element.send_keys(self._keys(value))

    def c_send_keys(self, cmd, target, value):
        self._find(target, cmd.targets).send_keys(self._keys(value))

    def c_select(self, cmd, target, value):
        select = Select(self._find(target, cmd.targets))
        kind, sep, text = value.partition("=")
        if not sep:
            kind, text = "label", value
        {"label": select.select_by_visible_text, "value": select.select_by_value,
         "index": lambda v: select.select_by_index(int(v)),
         "id": lambda v: select.select_by_value(select._el.find_element("id", v).get_attribute("value"))}[kind](text)

    def c_check(self, cmd, target, value, want: bool = True):
        element = self._find(target, cmd.targets, clickable=True)
        if element.is_selected() != want:
            element.click()

    def c_uncheck(self, cmd, target, value):
        self.c_check(cmd, target, value, want=False)

    def c_submit(self, cmd, target, value):
        self._find(target, cmd.targets).submit()

    def c_pause(self, cmd, target, value):
        time.sleep(float(target or value or 0) / 1000)

    def c_wait_present(self, cmd, target, value):
        self._wait(float(value or self.timeout * 1000) / 1000).until(EC.presence_of_element_located(locator.parse(target)))

    def c_wait_visible(self, cmd, target, value):
        self._wait(float(value or self.timeout * 1000) / 1000).until(EC.visibility_of_element_located(locator.parse(target)))

    def c_wait_not_present(self, cmd, target, value):
        by, sel = locator.parse(target)
        self._wait(float(value or self.timeout * 1000) / 1000).until(lambda d: not d.find_elements(by, sel))

    def c_wait_not_visible(self, cmd, target, value):
        self._wait(float(value or self.timeout * 1000) / 1000).until(EC.invisibility_of_element_located(locator.parse(target)))

    def c_wait_editable(self, cmd, target, value):
        by, sel = locator.parse(target)
        self._wait(float(value or self.timeout * 1000) / 1000).until(
            lambda d: (lambda e: e and e[0].is_enabled() and e[0].get_attribute("readonly") is None)(d.find_elements(by, sel)))

    def c_text(self, cmd, target, value):
        return self._check(self._find(target, cmd.targets).text, value, "글")

    def c_not_text(self, cmd, target, value):
        actual = self._find(target, cmd.targets).text
        if actual == value:
            raise CheckFailed(f"글이 {value!r}이면 안 됨")
        return f"글 = {actual!r}"

    def c_title(self, cmd, target, value):
        return self._check(self.driver.title, target, "제목")

    def c_value(self, cmd, target, value):
        return self._check(self._find(target, cmd.targets).get_attribute("value"), value, "값")

    def c_present(self, cmd, target, value):
        self._find(target, cmd.targets)
        return "있음"

    def c_not_present(self, cmd, target, value):
        if self.driver.find_elements(*locator.parse(target)):
            raise CheckFailed(f"요소가 있으면 안 됨: {target}")
        return "없음"

    def c_checked(self, cmd, target, value):
        return self._check(self._find(target, cmd.targets).is_selected(), True, "선택")

    def c_not_checked(self, cmd, target, value):
        return self._check(self._find(target, cmd.targets).is_selected(), False, "선택")

    def c_store(self, cmd, target, value):
        self.vars[value] = target

    def c_store_text(self, cmd, target, value):
        self.vars[value] = self._find(target, cmd.targets).text
        return f"{value} = {self.vars[value]!r}"

    def c_store_value(self, cmd, target, value):
        self.vars[value] = self._find(target, cmd.targets).get_attribute("value") or ""
        return f"{value} = {self.vars[value]!r}"

    def c_store_title(self, cmd, target, value):
        self.vars[value or target] = self.driver.title
        return f"{value or target} = {self.driver.title!r}"

    def c_store_attribute(self, cmd, target, value):
        where, _, attribute = target.rpartition("@")
        self.vars[value] = self._find(where).get_attribute(attribute) or ""
        return f"{value} = {self.vars[value]!r}"

    def c_store_window_handle(self, cmd, target, value):
        self.vars[target] = self.driver.current_window_handle

    def c_execute_script(self, cmd, target, value):
        result = self.driver.execute_script(target)
        if value:
            self.vars[value] = result
            return f"{value} = {result!r}"

    def c_run_script(self, cmd, target, value):
        self.driver.execute_script(target)

    def c_select_frame(self, cmd, target, value):
        switch = self.driver.switch_to
        if target == "relative=top":
            switch.default_content()
        elif target == "relative=parent":
            switch.parent_frame()
        elif target.startswith("index="):
            switch.frame(int(target.split("=", 1)[1]))
        else:
            switch.frame(self._find(target, cmd.targets))

    def c_select_window(self, cmd, target, value):
        handles = self.driver.window_handles
        if target.startswith("handle="):
            handle = target.split("=", 1)[1]
        elif target == "win_ser_local":
            handle = handles[0]
        elif target.startswith("win_ser_"):
            handle = handles[int(target.rsplit("_", 1)[1])]
        else:
            handle = target
        self.driver.switch_to.window(handle)

    def c_close(self, cmd, target, value):
        self.driver.close()

    def _alert(self):
        try:
            return self._wait().until(EC.alert_is_present())
        except TimeoutException:
            raise NoAlertPresentException("알림 창이 없음") from None

    def c_accept_alert(self, cmd, target, value):
        self._alert().accept()

    def c_dismiss_alert(self, cmd, target, value):
        self._alert().dismiss()

    def c_alert_text(self, cmd, target, value):
        alert = self._alert()
        text = alert.text
        alert.accept()
        return self._check(text, target, "알림 글")


def _both(name: str, method) -> dict:
    """assertX·verifyX를 같은 함수로(실패 시 멈출지는 run_test가 이름으로 정함)."""
    return {f"assert{name}": method, f"verify{name}": method}


COMMANDS = {
    "open": Runner.c_open,
    "setWindowSize": Runner.c_set_window_size,
    "click": Runner.c_click,
    "clickAt": Runner.c_click,
    "doubleClick": Runner.c_double_click,
    "doubleClickAt": Runner.c_double_click,
    "mouseOver": Runner.c_mouse_over,
    "type": Runner.c_type,
    "sendKeys": Runner.c_send_keys,
    "select": Runner.c_select,
    "addSelection": Runner.c_select,
    "check": Runner.c_check,
    "uncheck": Runner.c_uncheck,
    "submit": Runner.c_submit,
    "pause": Runner.c_pause,
    "waitForElementPresent": Runner.c_wait_present,
    "waitForElementVisible": Runner.c_wait_visible,
    "waitForElementNotPresent": Runner.c_wait_not_present,
    "waitForElementNotVisible": Runner.c_wait_not_visible,
    "waitForElementEditable": Runner.c_wait_editable,
    **_both("Text", Runner.c_text),
    **_both("NotText", Runner.c_not_text),
    **_both("Title", Runner.c_title),
    **_both("Value", Runner.c_value),
    **_both("ElementPresent", Runner.c_present),
    **_both("ElementNotPresent", Runner.c_not_present),
    **_both("Checked", Runner.c_checked),
    **_both("NotChecked", Runner.c_not_checked),
    "assertAlert": Runner.c_alert_text,
    "assertConfirmation": Runner.c_alert_text,
    "webdriverChooseOkOnVisibleConfirmation": Runner.c_accept_alert,
    "webdriverChooseCancelOnVisibleConfirmation": Runner.c_dismiss_alert,
    "store": Runner.c_store,
    "storeText": Runner.c_store_text,
    "storeValue": Runner.c_store_value,
    "storeTitle": Runner.c_store_title,
    "storeAttribute": Runner.c_store_attribute,
    "storeWindowHandle": Runner.c_store_window_handle,
    "executeScript": Runner.c_execute_script,
    "runScript": Runner.c_run_script,
    "selectFrame": Runner.c_select_frame,
    "selectWindow": Runner.c_select_window,
    "close": Runner.c_close,
}
