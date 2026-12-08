# 수정일시: 2026-12-08 10:11
"""화면 캡처. 보이는 화면, 페이지 전체, 특정 노드(주로 표), 좌표 영역.

크롬·엣지(크로미움)는 개발자 도구 프로토콜(CDP) Page.captureScreenshot의 captureBeyondViewport로 화면보다 큰
노드·페이지도 한 장으로 받는다. 그 밖의 브라우저는 셀레늄 기본 캡처(노드는 보이는 부분, 영역은 보이는 화면을 잘라)를 쓴다.

캡처 지정(snap) 문법. 셀레늄 IDE의 echo 대상이나 명령 설명(comment)에 적는다.
    snap                       보이는 화면
    snap page                  페이지 전체
    snap <찾기 표현>           그 노드만. 예: snap css=table.result, snap id=grid, snap //table[1]
    snap <표현> & <표현> …     여러 노드를 감싸는 영역 한 장. 예: snap css=#message & css=#grid(결과 글과 표)
    snap region=x,y,너비,높이   페이지 좌표(CSS 픽셀) 영역
"""
from __future__ import annotations

import base64
import io
from dataclasses import dataclass

from timesnap import locator

SNAP_WORD = "snap"
JOIN = " & "            # 여러 노드를 한 장으로. CSS의 + ~ >와 겹치지 않는 글자


@dataclass
class SnapSpec:
    kind: str           # viewport, page, element, region
    target: str = ""    # element면 찾기 표현(여럿이면 ' & '로 이음), region이면 "x,y,w,h"

    @property
    def label(self) -> str:
        return {"viewport": "보이는 화면", "page": "페이지 전체"}.get(self.kind) or f"{self.kind} {self.target}"

    @property
    def locators(self) -> list[str]:
        return [part.strip() for part in self.target.split(JOIN.strip()) if part.strip()]


def parse_snap(text: str) -> SnapSpec | None:
    """'snap …' 글 → SnapSpec. snap으로 시작하지 않으면 None."""
    stripped = (text or "").strip()
    word, _, rest = stripped.partition(" ")
    if word.lower() != SNAP_WORD:
        return None
    rest = rest.strip()
    if not rest:
        return SnapSpec("viewport")
    if rest.lower() == "page":
        return SnapSpec("page")
    if rest.lower().startswith("region="):
        values = rest.split("=", 1)[1]
        numbers = [part.strip() for part in values.split(",")]
        if len(numbers) != 4 or not all(n.replace(".", "", 1).isdigit() for n in numbers):
            raise ValueError(f"snap region은 region=x,y,너비,높이(숫자 넷)여야 함: {rest!r}")
        return SnapSpec("region", ",".join(numbers))
    spec = SnapSpec("element", rest)
    for part in spec.locators:                # 찾기 표현 형식만 확인
        locator.parse(part)
    return spec


def is_chromium(driver) -> bool:
    return hasattr(driver, "execute_cdp_cmd")


def clip(driver, x: float, y: float, width: float, height: float) -> bytes:
    shot = driver.execute_cdp_cmd("Page.captureScreenshot", {
        "format": "png", "captureBeyondViewport": True,
        "clip": {"x": x, "y": y, "width": max(width, 1), "height": max(height, 1), "scale": 1}})
    return base64.b64decode(shot["data"])


def viewport(driver) -> bytes:
    return driver.get_screenshot_as_png()


def page(driver) -> bytes:
    if not is_chromium(driver):
        return viewport(driver)
    width, height = driver.execute_script(
        "const d = document.documentElement, b = document.body;"
        "return [Math.max(d.scrollWidth, b ? b.scrollWidth : 0), Math.max(d.scrollHeight, b ? b.scrollHeight : 0)];")
    return clip(driver, 0, 0, width, height)


def element(driver, el) -> bytes:
    return elements(driver, [el])


def client_box(driver, els: list) -> list[float]:
    """노드들을 감싸는 상자(지금 문서의 보이는 화면 좌표) [왼, 위, 오른, 아래]."""
    return driver.execute_script(
        "const rs = Array.from(arguments).map(e => e.getBoundingClientRect());"
        "return [Math.min(...rs.map(r => r.left)), Math.min(...rs.map(r => r.top)),"
        " Math.max(...rs.map(r => r.right)), Math.max(...rs.map(r => r.bottom))];", *els)


def elements(driver, els: list) -> bytes:
    """노드들을 감싸는 영역(페이지 좌표) 한 장. 노드 하나면 그 노드만."""
    if not is_chromium(driver) and len(els) == 1:
        return els[0].screenshot_as_png
    left, top, right, bottom = client_box(driver, els)
    scroll_x, scroll_y = driver.execute_script("return [window.scrollX, window.scrollY];")
    left, right, top, bottom = left + scroll_x, right + scroll_x, top + scroll_y, bottom + scroll_y
    if is_chromium(driver):
        return clip(driver, left, top, right - left, bottom - top)
    return region(driver, f"{left},{top},{right - left},{bottom - top}")


def region(driver, spec: str) -> bytes:
    x, y, width, height = (float(n) for n in spec.split(","))
    if is_chromium(driver):
        return clip(driver, x, y, width, height)
    from PIL import Image

    ratio, scroll_x, scroll_y = driver.execute_script(
        "return [window.devicePixelRatio || 1, window.scrollX, window.scrollY];")
    image = Image.open(io.BytesIO(viewport(driver)))
    box = tuple(int(v * ratio) for v in (x - scroll_x, y - scroll_y, x - scroll_x + width, y - scroll_y + height))
    out = io.BytesIO()
    image.crop(box).save(out, format="PNG")
    return out.getvalue()
