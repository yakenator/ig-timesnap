# 수정일시: 2026-12-08 09:15
"""브라우저 드라이버 만들기(엣지·크롬).

드라이버 실행 파일(msedgedriver.exe·chromedriver.exe)은 이 순서로 찾는다.
1. --driver로 준 경로
2. 실행 파일(timesnap.exe)과 같은 폴더, 그다음 지금 폴더에 있는 같은 이름의 파일
3. 없으면 셀레늄 매니저가 인터넷에서 받는다(폐쇄망에서는 안 되므로 1·2로 둔다). 브라우저 버전과 드라이버 버전이 맞아야 한다.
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


def create(browser: str = "edge", driver_path: str | None = None, headless: bool = False,
           window: str | None = None):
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
    if os.environ.get("TIMESNAP_BROWSER_BINARY"):
        options.binary_location = os.environ["TIMESNAP_BROWSER_BINARY"]
    driver = webdriver.Edge(options=options, service=service) if browser == "edge" else \
        webdriver.Chrome(options=options, service=service)
    return driver, found or "셀레늄 매니저(자동)"
