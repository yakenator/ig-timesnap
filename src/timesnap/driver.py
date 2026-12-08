# 수정일시: 2026-12-08 10:46
"""브라우저 드라이버 만들기(엣지·크롬).

드라이버 실행 파일(msedgedriver.exe·chromedriver.exe)은 이 순서로 찾는다.
1. --driver로 준 경로
2. 실행 파일(timesnap.exe)과 같은 폴더, 그다음 지금 폴더에 있는 같은 이름의 파일
3. 없으면 셀레늄 매니저가 인터넷에서 받는다(폐쇄망에서는 안 되므로 1·2로 둔다). 브라우저 버전과 드라이버 버전이 맞아야 한다.

로그인 유지(profile): 브라우저 프로필 폴더를 정해 두면 로그인(SSO·MFA) 상태가 녹화와 실행 사이에 남는다.
같은 프로필을 쓰는 브라우저는 한 번에 하나만 띄울 수 있다.

알림 창(prompt): 녹화 브라우저는 'ignore'로 띄운다. 기본값이면 알림 창이 떠 있을 때 녹화의 주기 조회가 그 창을 닫아 버린다.
콘솔 기록(console_log): 녹화 브라우저는 콘솔 기록을 모두 남기게 한다(녹화 스크립트가 동작을 콘솔로도 넘김).
"""
from __future__ import annotations

import os
import sys
from pathlib import Path

from selenium import webdriver

BROWSERS = ("edge", "chrome")
DRIVER_FILES = {"edge": ("msedgedriver.exe", "msedgedriver"), "chrome": ("chromedriver.exe", "chromedriver")}


def find_driver(browser: str, given: str | None = None) -> str | None:
    if given:
        if not Path(given).is_file():
            raise FileNotFoundError(f"드라이버 파일이 없음: {given}")
        return given
    folders = [Path(sys.executable).resolve().parent if getattr(sys, "frozen", False) else None, Path.cwd()]
    for folder in (f for f in folders if f):
        for name in DRIVER_FILES[browser]:
            candidate = folder / name
            if candidate.is_file():
                return str(candidate)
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
