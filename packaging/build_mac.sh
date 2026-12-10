#!/bin/sh
# 수정일시: 2026-12-10 11:05
# 맥에서 실행 파일 하나(dist/timesnap)와 옮기기용 압축(dist/timesnap-<버전>-macos-<CPU>-<빌드 일시>.zip)을 만든다.
# 인터넷이 되는 맥에서 돌린다(파이썬 3.10 이상). 만든 CPU 종류(arm64 = M 칩, x86_64 = 인텔)에서만 돈다.
# 파이썬은 PYTHON 환경변수, python3.13 ~ python3.10, python3 순으로 3.10 이상인 첫 것을 쓴다.
#   예: PYTHON=/opt/homebrew/bin/python3.12 packaging/build_mac.sh
set -e
cd "$(dirname "$0")/.."

PY=""
for candidate in "$PYTHON" python3.13 python3.12 python3.11 python3.10 python3; do
    [ -n "$candidate" ] || continue
    command -v "$candidate" >/dev/null 2>&1 || continue
    if "$candidate" -c 'import sys; sys.exit(sys.version_info < (3, 10))' 2>/dev/null; then
        PY="$candidate"
        break
    fi
done
if [ -z "$PY" ]; then
    echo "[오류] 파이썬 3.10 이상이 없음. PYTHON=/경로/python3 로 지정하세요" >&2
    exit 1
fi
echo "파이썬: $("$PY" -c 'import sys; print(sys.executable, sys.version.split()[0])')"

STAMP=$("$PY" packaging/build_info.py)
"$PY" -m venv .venv-build
.venv-build/bin/python -m pip install --upgrade pip
.venv-build/bin/python -m pip install . pyinstaller
.venv-build/bin/pyinstaller --noconfirm --clean --onefile --name timesnap --collect-all selenium \
    --add-data src/timesnap/icons:timesnap/icons src/timesnap/__main__.py

VERSION=$(.venv-build/bin/python -c 'import timesnap; print(timesnap.__version__)')
ZIP="dist/timesnap-$VERSION-macos-$(uname -m)-$STAMP.zip"
rm -f "$ZIP"
ditto -c -k dist/timesnap "$ZIP"
rm -f src/timesnap/_build.py
echo
echo "만든 파일: $(pwd)/dist/timesnap"
echo "옮기기용: $(pwd)/$ZIP"
