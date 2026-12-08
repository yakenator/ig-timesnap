# 수정일시: 2026-12-08 13:40
"""실행 결과를 엑셀(.xlsx)로 저장한다. 엑셀이 깔려 있지 않아도 된다(openpyxl).

- 요약 시트: 실행 정보(프로젝트, .side 파일, 브라우저, 시각, 캡처 모드)와 테스트별 결과 표(시트로 가는 링크).
- 테스트마다 시트 하나: 단계 표(번호, 시각, 명령, 대상, 값, 결과, 메시지)와 캡처 이미지. 캡처는 그 단계 줄의 '캡처' 칸에
  붙이고, 한 단계에 캡처가 여럿이면 다음 줄에 이어 붙인다. 이미지는 가로 IMAGE_WIDTH 픽셀에 맞춰 줄이고, 세로로 긴
  캡처(표 등)는 여러 줄에 걸쳐 놓아 다음 단계와 겹치지 않게 한다.

증적 엑셀(add_evidence_row): '증적' 시트 하나에 saveExcel 명령(없으면 항목이 끝날 때)마다 한 줄. A칸 = 테이블명,
B칸부터 그때까지 모은 캡처(capture·snap 지정만, 실패 화면은 빼고)를 찍은 순서대로 한 칸에 한 장(건수 → truncate → 건수면 B·C·D).
첫 줄은 머리(EVIDENCE_HEADERS: 테이블명·삭제 전·삭제 명령·삭제 후, 넘는 칸은 캡처 n).
캡처는 가로 EVIDENCE_WIDTH, 세로 한 줄 최대 높이에 맞춰 비율대로 줄인다. 파일이 없으면 만들고, 있으면 그 아래 줄에 더한다.
"""
from __future__ import annotations

import re
from datetime import datetime
from pathlib import Path

from openpyxl import Workbook, load_workbook
from openpyxl.drawing.image import Image as XLImage
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter
from PIL import Image

from timesnap.runner import FAIL, PASS, SKIP, STOP, Shot, TestResult

IMAGE_WIDTH = 520                 # 엑셀에 붙일 때 가로 픽셀
MAX_ROW_POINTS = 409              # 엑셀 한 줄 최대 높이(포인트)
PX_TO_POINTS = 0.75
EVIDENCE_SHEET = "증적"
EVIDENCE_HEADERS = ("테이블명", "삭제 전", "삭제 명령", "삭제 후")   # 넘는 캡처 칸은 "캡처 n"
EVIDENCE_WIDTH = 900              # 증적 엑셀 캡처 최대 가로 픽셀
EVIDENCE_HEIGHT = int((MAX_ROW_POINTS - 6) / PX_TO_POINTS)    # 한 줄에 들어가는 최대 세로 픽셀(넘으면 비율대로 줄임)
HEADER_FILL = PatternFill("solid", fgColor="F2F2F2")
COLORS = {PASS: "2E7D32", FAIL: "C62828", SKIP: "757575", STOP: "E65100"}
STEP_HEADERS = ("번호", "시각", "명령", "대상", "값", "결과", "메시지", "캡처")
STEP_WIDTHS = (6, 10, 18, 36, 22, 8, 36, IMAGE_WIDTH / 7 + 2)
SUMMARY_HEADERS = ("번호", "테스트", "결과", "단계", "성공", "실패", "건너뜀", "캡처", "시작", "걸린 시간(초)", "시트")
TOP = Alignment(vertical="top", wrap_text=True)


def _sheet_name(no: int, name: str, used: set[str]) -> str:
    base = re.sub(r"[\[\]:*?/\\]", "_", f"{no:02d}_{name}")[:31]
    candidate, n = base, 2
    while candidate in used or candidate == "요약":
        candidate = f"{base[:28]}~{n}"
        n += 1
    used.add(candidate)
    return candidate


def _header(ws, row: int, headers) -> None:
    for col, title in enumerate(headers, 1):
        cell = ws.cell(row=row, column=col, value=title)
        cell.font, cell.fill = Font(bold=True), HEADER_FILL


def _status_cell(cell, status: str) -> None:
    cell.value = status
    cell.font = Font(bold=True, color=COLORS.get(status, "000000"))


def _place_image(ws, row: int, column: str, path: Path, max_width: int = IMAGE_WIDTH) -> int:
    """row의 column 칸에 이미지를 붙이고, 이미지 높이만큼 줄 높이를 잡는다. 다음에 쓸 줄 번호를 돌려준다."""
    with Image.open(path) as image:
        width, height = image.size
    scale = min(1.0, max_width / width) if width else 1.0
    picture = XLImage(str(path))
    picture.width, picture.height = int(width * scale), int(height * scale)
    ws.add_image(picture, f"{column}{row}")
    remaining = picture.height * PX_TO_POINTS + 6
    current = row
    while True:
        part = min(remaining, MAX_ROW_POINTS)
        ws.row_dimensions[current].height = max(ws.row_dimensions[current].height or 0, part)
        remaining -= part
        current += 1
        if remaining <= 0:
            return current


def write(path: Path, project_name: str, results: list[TestResult], info: list[tuple[str, str]]) -> Path:
    workbook = Workbook()
    summary = workbook.active
    summary.title = "요약"
    summary.cell(row=1, column=1, value=f"ig-timesnap 실행 결과 - {project_name}").font = Font(bold=True, size=14)
    row = 3
    for key, value in info:
        summary.cell(row=row, column=1, value=key).font = Font(bold=True)
        summary.cell(row=row, column=2, value=value)
        row += 1
    row += 1
    table_row = row
    _header(summary, table_row, SUMMARY_HEADERS)
    used: set[str] = set()
    for result in results:
        name = _sheet_name(result.no, result.name, used)
        _write_test(workbook.create_sheet(name), result)
        row += 1
        seconds = round((result.ended - result.started).total_seconds(), 1) if result.ended else None
        values = (result.no, result.name, None, len(result.steps), result.count(PASS), result.count(FAIL),
                  result.count(SKIP), sum(len(s.shots) for s in result.steps), result.started.strftime("%Y-%m-%d %H:%M:%S"),
                  seconds, name)
        for col, value in enumerate(values, 1):
            summary.cell(row=row, column=col, value=value)
        _status_cell(summary.cell(row=row, column=3), result.status)
        link = summary.cell(row=row, column=11)
        link.hyperlink, link.font = f"#'{name}'!A1", Font(color="1F4E79", underline="single")
    for col, width in enumerate((16, 32, 8, 6, 6, 6, 8, 6, 20, 14, 34), 1):    # A는 실행 정보 이름 칸도 겸한다
        summary.column_dimensions[get_column_letter(col)].width = width
    path.parent.mkdir(parents=True, exist_ok=True)
    workbook.save(path)
    return path


def _write_test(ws, result: TestResult) -> None:
    ws.cell(row=1, column=1, value=f"{result.no}. {result.name}").font = Font(bold=True, size=13)
    ws.cell(row=2, column=1, value="결과").font = Font(bold=True)
    _status_cell(ws.cell(row=2, column=2), result.status)
    ws.cell(row=2, column=3, value=f"시작 {result.started:%Y-%m-%d %H:%M:%S}"
                                   + (f", 끝 {result.ended:%H:%M:%S}" if result.ended else ""))
    _header(ws, 4, STEP_HEADERS)
    ws.freeze_panes = "A5"
    for col, width in enumerate(STEP_WIDTHS, 1):
        ws.column_dimensions[get_column_letter(col)].width = width
    row = 5
    image_column = get_column_letter(len(STEP_HEADERS))
    for step in result.steps:
        values = (step.no, step.at.strftime("%H:%M:%S"), step.command, step.target, step.value, None, step.message)
        for col, value in enumerate(values, 1):
            ws.cell(row=row, column=col, value=value).alignment = TOP
        _status_cell(ws.cell(row=row, column=6), step.status)
        if not step.shots:
            row += 1
            continue
        for index, shot in enumerate(step.shots):
            if index:
                ws.cell(row=row, column=7, value=shot.label).alignment = TOP
            elif not step.message:
                ws.cell(row=row, column=7, value=shot.label).alignment = TOP
            row = _place_image(ws, row, image_column, shot.path)


def add_evidence_row(path: Path, name: str, shots: list[Shot]) -> int:
    """증적 엑셀 '증적' 시트에 한 줄을 더하고 저장한다(파일·시트가 없으면 만듦). 쓴 줄 번호를 돌려준다."""
    if path.exists():
        workbook = load_workbook(path)
    else:
        workbook = Workbook()
        workbook.remove(workbook.active)
    if EVIDENCE_SHEET in workbook.sheetnames:
        ws = workbook[EVIDENCE_SHEET]
    else:
        ws = workbook.create_sheet(EVIDENCE_SHEET, 0)
        ws.freeze_panes = "B2"
        ws.column_dimensions["A"].width = 24
    columns = max(len(shots), ws.max_column - 1)
    _header(ws, 1, [EVIDENCE_HEADERS[i] if i < len(EVIDENCE_HEADERS) else f"캡처 {i}" for i in range(columns + 1)])
    row = ws.max_row + 1
    ws.cell(row=row, column=1, value=name).alignment = Alignment(vertical="center", wrap_text=True)
    tallest = 0
    for column, shot in enumerate(shots, 2):
        with Image.open(shot.path) as image:
            width, height = image.size
        scale = min(1.0, EVIDENCE_WIDTH / width, EVIDENCE_HEIGHT / height) if width and height else 1.0
        picture = XLImage(str(shot.path))
        picture.width, picture.height = max(1, int(width * scale)), max(1, int(height * scale))
        letter = get_column_letter(column)
        ws.add_image(picture, f"{letter}{row}")
        ws.column_dimensions[letter].width = max(ws.column_dimensions[letter].width or 0, picture.width / 7 + 2)
        tallest = max(tallest, picture.height)
    if tallest:
        ws.row_dimensions[row].height = min(MAX_ROW_POINTS, tallest * PX_TO_POINTS + 6)
    path.parent.mkdir(parents=True, exist_ok=True)
    workbook.save(path)
    return row


def default_path(out_dir: Path, project_name: str, started: datetime) -> Path:
    safe = re.sub(r'[\\/:*?"<>|\s]+', "_", project_name).strip("_") or "timesnap"
    return out_dir / f"{safe}_{started:%Y%m%d_%H%M%S}.xlsx"
