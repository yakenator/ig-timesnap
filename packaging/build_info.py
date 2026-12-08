# 수정일시: 2026-12-08 16:55
"""빌드 일시(한국 시각)를 src/timesnap/_build.py에 적고, 꾸러미 이름에 붙일 도장(YYYYMMDD_HHMM)을 출력한다.

build_exe.bat·build_mac.sh가 pip install 전에 부른다. _build.py는 git에 넣지 않고 빌드가 끝나면 지운다.
"""
from datetime import datetime, timedelta, timezone
from pathlib import Path

now = datetime.now(timezone(timedelta(hours=9)))
target = Path(__file__).resolve().parent.parent / "src" / "timesnap" / "_build.py"
target.write_text(f'BUILD = "{now:%Y-%m-%d %H:%M}"\n', encoding="utf-8")
print(f"{now:%Y%m%d_%H%M}")
