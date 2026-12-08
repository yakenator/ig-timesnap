# 수정일시: 2026-12-08 16:55
"""ig-timesnap: 웹 화면 절차를 녹화·편집·실행하며 부분 캡처를 엑셀에 붙여 저장한다."""

__version__ = "0.1.0"

try:
    from timesnap._build import BUILD
except ImportError:
    BUILD = ""

VERSION_LABEL = f"{__version__} (빌드 {BUILD})" if BUILD else __version__
