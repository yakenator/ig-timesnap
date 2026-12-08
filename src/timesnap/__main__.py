# 수정일시: 2026-12-08 09:15
"""python -m timesnap, 그리고 실행 파일(.exe)의 진입점."""
import sys

from timesnap.cli import main

if __name__ == "__main__":
    sys.exit(main())
