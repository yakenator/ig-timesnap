# 수정일시: 2026-12-08 09:15
"""셀레늄 IDE 찾기 표현(id=…, css=…, xpath=… 등) → 셀레늄 By."""
from __future__ import annotations

from selenium.webdriver.common.by import By

PREFIXES = {
    "id": By.ID,
    "name": By.NAME,
    "css": By.CSS_SELECTOR,
    "xpath": By.XPATH,
    "linkText": By.LINK_TEXT,
    "link": By.LINK_TEXT,
    "partialLinkText": By.PARTIAL_LINK_TEXT,
}


def parse(locator: str) -> tuple[str, str]:
    """'css=#a' → (By.CSS_SELECTOR, '#a'). 접두어 없이 //나 (로 시작하면 xpath, 그 밖은 id로 본다(셀레늄 IDE와 같음)."""
    text = locator.strip()
    if not text:
        raise ValueError("찾기 표현이 비어 있음")
    if text.startswith(("//", "(")):
        return By.XPATH, text
    key, sep, rest = text.partition("=")
    if sep and key in PREFIXES:
        return PREFIXES[key], rest
    return By.ID, text
