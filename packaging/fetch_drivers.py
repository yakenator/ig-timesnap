# 수정일시: 2026-12-08 16:32
"""Windows 꾸러미에 넣을 드라이버를 받는다(파이썬 표준 라이브러리만 씀, 인터넷 필요).

  python packaging/fetch_drivers.py <꾸러미 폴더>/drivers [--majors 6]

지금 안정판 큰 버전부터 아래로 --majors개(기본 6, 약 6개월)를 받아 drivers/edge/<큰 버전>/msedgedriver.exe,
drivers/chrome/<큰 버전>/chromedriver.exe로 둔다. 실행할 때 설치된 브라우저 큰 버전의 것을 고른다(timesnap/driver.py).
"""
from __future__ import annotations

import argparse
import io
import json
import sys
import urllib.request
import zipfile
from pathlib import Path

EDGE = "https://msedgedriver.microsoft.com"
CHROME = "https://googlechromelabs.github.io/chrome-for-testing"


def get(url: str) -> bytes:
    with urllib.request.urlopen(url, timeout=120) as response:
        return response.read()


def edge_text(url: str) -> str:
    data = get(url)
    for encoding in ("utf-16", "utf-8-sig"):
        try:
            text = data.decode(encoding).strip()
        except UnicodeDecodeError:
            continue
        if text[:1].isdigit():
            return text
    raise ValueError(f"버전 글을 읽지 못함: {url}")


def unpack(archive: bytes, member: str, target: Path) -> None:
    with zipfile.ZipFile(io.BytesIO(archive)) as zf:
        name = next(n for n in zf.namelist() if n.rsplit("/", 1)[-1] == member)
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(zf.read(name))


def fetch_edge(out: Path, majors: int) -> list[str]:
    stable = int(edge_text(f"{EDGE}/LATEST_STABLE").split(".")[0])
    done = []
    for major in range(stable, stable - majors, -1):
        version = edge_text(f"{EDGE}/LATEST_RELEASE_{major}_WINDOWS")
        unpack(get(f"{EDGE}/{version}/edgedriver_win64.zip"), "msedgedriver.exe", out / "edge" / str(major) / "msedgedriver.exe")
        done.append(version)
        print(f"엣지 드라이버 {version}", flush=True)
    return done


def fetch_chrome(out: Path, majors: int) -> list[str]:
    stable = int(json.loads(get(f"{CHROME}/last-known-good-versions.json"))["channels"]["Stable"]["version"].split(".")[0])
    milestones = json.loads(get(f"{CHROME}/latest-versions-per-milestone-with-downloads.json"))["milestones"]
    done = []
    for major in range(stable, stable - majors, -1):
        entry = milestones[str(major)]
        url = next(d["url"] for d in entry["downloads"]["chromedriver"] if d["platform"] == "win64")
        unpack(get(url), "chromedriver.exe", out / "chrome" / str(major) / "chromedriver.exe")
        done.append(entry["version"])
        print(f"크롬 드라이버 {entry['version']}", flush=True)
    return done


def main() -> int:
    parser = argparse.ArgumentParser(description="Windows 꾸러미용 엣지·크롬 드라이버 받기")
    parser.add_argument("out", help="drivers 폴더")
    parser.add_argument("--majors", type=int, default=6, help="안정판부터 아래로 받을 큰 버전 수(기본 6)")
    args = parser.parse_args()
    out = Path(args.out)
    edge = fetch_edge(out, args.majors)
    chrome = fetch_chrome(out, args.majors)
    (out / "버전.txt").write_text("엣지: " + ", ".join(edge) + "\n크롬: " + ", ".join(chrome) + "\n", encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main())
