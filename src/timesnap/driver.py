# 수정일시: 2026-12-10 10:15
"""브라우저 드라이버 만들기(엣지·크롬).

드라이버 실행 파일(msedgedriver.exe·chromedriver.exe)은 이 순서로 찾는다. 브라우저와 드라이버의 큰 버전이 같아야 한다.
1. --driver로 준 경로
2. 실행 파일(timesnap.exe)과 같은 폴더, 그다음 지금 폴더에 있는 같은 이름의 파일
3. drivers/<브라우저>/<큰 버전>/ 가운데 설치된 브라우저 큰 버전의 것. 같은 폴더·지금 폴더의 drivers, 그다음
   timesnap.exe 안에 넣은 drivers(빌드 때 --add-data로 넣은 엣지 드라이버) 순서.
   브라우저 버전은 레지스트리, 없으면 설치 폴더 이름으로 읽는다. drivers는 있는데 맞는 버전이 없으면 오류로 알린다.
4. 없으면 셀레늄 매니저가 인터넷에서 받는다(폐쇄망에서는 안 되므로 1~3으로 둔다).

로그인 유지(profile): 브라우저 프로필 폴더를 정해 두면 로그인(SSO·MFA) 상태가 녹화와 실행 사이에 남는다.
같은 프로필을 쓰는 브라우저는 한 번에 하나만 띄울 수 있다.

알림 창(prompt): 녹화 브라우저는 'ignore'로 띄운다. 기본값이면 알림 창이 떠 있을 때 녹화의 주기 조회가 그 창을 닫아 버린다.
콘솔 기록(console_log): 녹화 브라우저는 콘솔 기록을 모두 남기게 한다(녹화 스크립트가 동작을 콘솔로도 넘김).
"""
from __future__ import annotations

import os
import re
import sys
from pathlib import Path

from selenium import webdriver

BROWSERS = ("edge", "chrome")
DRIVER_FILES = {"edge": ("msedgedriver.exe", "msedgedriver"), "chrome": ("chromedriver.exe", "chromedriver")}
BROWSER_NAMES = {"edge": "엣지", "chrome": "크롬"}
EDGE_ID = "{56EB18F8-B008-4CBD-B6D2-8C97FE7E9062}"
CHROME_ID = "{8A69D345-D564-463c-AFF1-A69D9E530F96}"
REGISTRY = {
    "edge": [("HKEY_CURRENT_USER", r"Software\Microsoft\Edge\BLBeacon", "version"),
             ("HKEY_LOCAL_MACHINE", rf"SOFTWARE\WOW6432Node\Microsoft\EdgeUpdate\Clients\{EDGE_ID}", "pv"),
             ("HKEY_LOCAL_MACHINE", rf"SOFTWARE\Microsoft\EdgeUpdate\Clients\{EDGE_ID}", "pv"),
             ("HKEY_CURRENT_USER", rf"Software\Microsoft\EdgeUpdate\Clients\{EDGE_ID}", "pv")],
    "chrome": [("HKEY_CURRENT_USER", r"Software\Google\Chrome\BLBeacon", "version"),
               ("HKEY_LOCAL_MACHINE", rf"SOFTWARE\WOW6432Node\Google\Update\Clients\{CHROME_ID}", "pv"),
               ("HKEY_LOCAL_MACHINE", rf"SOFTWARE\Google\Update\Clients\{CHROME_ID}", "pv"),
               ("HKEY_CURRENT_USER", rf"Software\Google\Update\Clients\{CHROME_ID}", "pv")],
}
INSTALL_DIRS = {"edge": ("Microsoft", "Edge", "Application"), "chrome": ("Google", "Chrome", "Application")}
VERSION = re.compile(r"^\d+\.\d+\.\d+\.\d+$")


def browser_version(browser: str) -> str | None:
    """Windows에 설치된 브라우저 버전(예: 158.0.4370.61). Windows가 아니거나 못 찾으면 None."""
    if sys.platform != "win32":
        return None
    import winreg

    for hive, path, name in REGISTRY[browser]:
        try:
            with winreg.OpenKey(getattr(winreg, hive), path) as key:
                value = str(winreg.QueryValueEx(key, name)[0])
        except OSError:
            continue
        if VERSION.match(value):
            return value
    found = []
    for base in (os.environ.get("PROGRAMFILES(X86)"), os.environ.get("PROGRAMFILES"), os.environ.get("LOCALAPPDATA")):
        folder = Path(base, *INSTALL_DIRS[browser]) if base else None
        if folder and folder.is_dir():
            found += [p.name for p in folder.iterdir() if p.is_dir() and VERSION.match(p.name)]
    return max(found, key=lambda v: tuple(int(n) for n in v.split(".")), default=None)


def _folders() -> list[Path]:
    exe = Path(sys.executable).resolve().parent if getattr(sys, "frozen", False) else None
    return [f for f in (exe, Path.cwd()) if f]


def find_driver(browser: str, given: str | None = None) -> str | None:
    if given:
        if not Path(given).is_file():
            raise FileNotFoundError(f"드라이버 파일이 없음: {given}")
        return given
    for folder in _folders():
        for name in DRIVER_FILES[browser]:
            candidate = folder / name
            if candidate.is_file():
                return str(candidate)
    bundled = getattr(sys, "_MEIPASS", None)
    roots = [(folder, str(folder / "drivers" / browser)) for folder in _folders()]
    if bundled:
        roots.append((Path(bundled), f"timesnap.exe 안 drivers\\{browser}"))
    version, tried = browser_version(browser), []
    for folder, label in roots:
        base = folder / "drivers" / browser
        if not base.is_dir():
            continue
        majors = sorted((p.name for p in base.iterdir() if p.is_dir() and p.name.isdigit()), key=int)
        major = version.split(".")[0] if version else (majors[-1] if majors else "")
        for name in DRIVER_FILES[browser]:
            candidate = base / major / name
            if major and candidate.is_file():
                return str(candidate)
        tried.append(f"{label}(큰 버전 {', '.join(majors) or '없음'})")
    if tried:
        installed = f"설치된 {BROWSER_NAMES[browser]} {version}" if version else f"{BROWSER_NAMES[browser]} 버전을 못 읽음"
        raise FileNotFoundError(f"{installed}. 맞는 드라이버가 없음: {', '.join(tried)}. "
                                f"그 큰 버전의 {DRIVER_FILES[browser][0]}를 timesnap.exe 옆에 두거나 '드라이버'(--driver)로 정하세요")
    return None


def default_profile(browser: str) -> str:
    return str(Path.home() / ".ig-timesnap" / f"{browser}-profile")


def create(browser: str = "edge", driver_path: str | None = None, headless: bool = False,
           window: str | None = None, profile: str | None = None, prompt: str | None = None,
           console_log: bool = False):
    if browser not in BROWSERS:
        raise ValueError(f"브라우저는 {', '.join(BROWSERS)} 중 하나여야 함: {browser!r}")
    found = find_driver(browser, driver_path)
    if browser == "edge":
        options, service = webdriver.EdgeOptions(), webdriver.EdgeService(executable_path=found)
    else:
        options, service = webdriver.ChromeOptions(), webdriver.ChromeService(executable_path=found)
    if headless:
        options.add_argument("--headless=new")
    if window:
        width, _, height = window.lower().partition("x")
        options.add_argument(f"--window-size={int(width)},{int(height)}")
    options.add_argument("--disable-search-engine-choice-screen")
    if prompt:
        options.unhandled_prompt_behavior = prompt
    if console_log:
        options.set_capability(("ms" if browser == "edge" else "goog") + ":loggingPrefs", {"browser": "ALL"})
    if profile:
        Path(profile).mkdir(parents=True, exist_ok=True)
        options.add_argument(f"--user-data-dir={profile}")
    if os.environ.get("TIMESNAP_BROWSER_BINARY"):
        options.binary_location = os.environ["TIMESNAP_BROWSER_BINARY"]
    driver = webdriver.Edge(options=options, service=service) if browser == "edge" else \
        webdriver.Chrome(options=options, service=service)
    return driver, found or "셀레늄 매니저(자동)"
