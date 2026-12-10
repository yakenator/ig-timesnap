# 수정일시: 2026-12-10 11:07
"""화면: 녹화·편집·실행(tkinter).

- 아이콘: 단추·구역 제목·탭·오른쪽 클릭 메뉴 글 왼쪽에 icons/의 그림(Material Icons, Apache 2.0, 16px 한 색).
  그림 파일이 없으면 글만 보인다.
- 모드: 켜면 최소 기능(시나리오 열기·테이블 목록·시작·진행 기록만). '최대 기능' 단추로 아래 전부가 보이고 '최소 기능'으로
  돌아간다(창 크기도 모드마다 따로). 최소 기능에서 고친 테이블 목록은 그 실행에만 쓰고 시나리오 파일에 저장하지 않는다.
- 파일: 시나리오(.json) 새로·열기·저장, 셀레늄 IDE .side 가져오기(준비·테이블마다 테스트를 고름).
- 녹화: 브라우저를 띄우고(시작 주소로), 녹화를 켜면 브라우저에서 한 동작이 지금 탭의 고른 단계 아래에 들어간다.
  주소 이동·뒤로·앞으로·새로고침 단추, 캡처 고르기(요소·여러 요소·끌어서 영역), 시간지연·엑셀 저장 단계 넣기.
  '시간 자동'(기본 켬)이면 앞 단계 뒤 1초 넘게 걸린 동작 앞에 걸린 시간만큼 pause를 넣는다.
- 편집: 탭 둘(준비 = 한 번, 테이블마다 = ${table}). 단계 표에서 고르고 아래 칸에서 고쳐 '적용'. 더하기·지우기·위로·아래로·
  켜기·끄기(끈 단계는 실행 안 함)·찾아 바꾸기(예: 녹화 때 쓴 테이블 이름 → ${table})·고른 단계 시험(녹화 브라우저에서).
  단계 표 오른쪽 클릭 메뉴: '테이블 마다로 복사'(준비 탭만, 고른 단계를 테이블마다 탭의 고른 단계 아래(없으면 끝)에
  복사하고 그 탭으로 옮김), '대기시간 통일하기'(두 탭, 고른 단계 중 pause의 시간을 물은 초로 맞춤).
- 실행: 테이블 목록(한 줄에 하나)만큼 '테이블마다' 단계를 돌며 캡처를 증적 엑셀에 붙인다(cli.execute를 따로 스레드로).
  실행 전에 테이블 수를 묻고, ${password}가 있으면 비밀번호를 묻는다(저장하지 않음). 로그인 유지(프로필)를 쓰면
  같은 프로필은 한 브라우저만 쓸 수 있으므로 녹화 브라우저를 닫고 실행한다.
브라우저·드라이버 조작은 모두 따로 스레드에서 하고, 결과는 큐로 받아 화면 스레드에서 그린다.
"""
from __future__ import annotations

import argparse
import copy
import os
import queue
import re
import subprocess
import sys
import tempfile
import threading
import tkinter as tk
from datetime import datetime
from pathlib import Path
from tkinter import filedialog, messagebox, simpledialog, ttk
from urllib.parse import urljoin

from timesnap import VERSION_LABEL, cli, scenario, side
from timesnap.recorder import Recorder
from timesnap.runner import ALL_COMMANDS, Runner
from timesnap.scenario import Scenario
from timesnap.side import Command, Test

TABS = (("setup", "준비(한 번)"), ("each", "테이블마다(${table})"))
COLUMNS = (("no", "번호", 46), ("command", "명령", 150), ("target", "대상", 360), ("value", "값", 260), ("comment", "설명", 150))
POLL_MS = 100
NONE = "(없음)"
HOST = re.compile(r"^(localhost|[^/?#]*[.:][^/?#]*)([/?#]|$)", re.I)
PAUSE_NOTE = re.compile(r"^\d+(\.\d+)?초 기다림")
COPY_TO_EACH = "테이블 마다로 복사"
UNIFY_PAUSE = "대기시간 통일하기"
SIZES = {True: (1320, 860), False: (720, 640)}          # 처음 창 크기: 최대 기능, 최소 기능
MIN_SIZES = {True: (1200, 660), False: (560, 480)}
ICON_DIR = Path(__file__).resolve().with_name("icons")
ICON_GAP = 4                                             # 아이콘과 글 사이(그림 오른쪽에 빈 칸으로 붙임)


def _with_scheme(text: str) -> str:
    """브라우저 주소 칸처럼 http:// 없이 적은 주소(www.a.com, localhost:8765)에 http://를 붙인다."""
    if not text or "://" in text or text.lower().startswith(("about:", "data:")):
        return text
    return "http://" + text


def _one_line(text: str) -> str:
    return (text or "").replace("\r", "").replace("\n", " ⏎ ")


def _pack_options(widget: tk.Widget, before: tk.Widget) -> dict:
    """숨겼다 다시 pack할 때 쓸 옵션: 지금 pack 옵션 + 자리(before 앞)."""
    return {**{k: v for k, v in widget.pack_info().items() if k != "in"}, "before": before}


def _open_path(path: Path) -> None:
    if sys.platform == "win32":
        os.startfile(str(path))
    elif sys.platform == "darwin":
        subprocess.Popen(["open", str(path)])
    else:
        subprocess.Popen(["xdg-open", str(path)])


class App:
    def __init__(self, root: tk.Tk, path: str | None = None):
        self.root = root
        self.events: queue.Queue = queue.Queue()
        self.recorder: Recorder | None = None
        self.rec_token = None
        self.recording = False
        self.opening = False
        self.runner: Runner | None = None
        self.run_thread: threading.Thread | None = None
        self.outcome: cli.Outcome | None = None
        self.path: Path | None = None
        self.dirty = False
        self.loading = False
        self.steps: dict[str, list[Command]] = {key: [] for key, _ in TABS}
        self.name_var = tk.StringVar()
        self.url_var = tk.StringVar()
        self.browser_var = tk.StringVar(value="edge")
        self.driver_var = tk.StringVar()
        self.profile_var = tk.BooleanVar(value=True)
        self.timeout_var = tk.StringVar(value="10")
        self.auto_wait_var = tk.BooleanVar(value=True)
        self.excel_var = tk.StringVar()
        self.address_var = tk.StringVar()
        self.pick_var = tk.StringVar()
        self.status_var = tk.StringVar(value="")
        self.full_mode: bool | None = None              # _build 끝에서 최소 기능으로 정함
        self.sizes = dict(SIZES)
        self.icons: dict[str, tk.PhotoImage | str] = {}
        self._build()
        for var in (self.name_var, self.url_var, self.browser_var, self.driver_var, self.profile_var, self.timeout_var,
                    self.excel_var):
            var.trace_add("write", lambda *_: self._changed())
        self.auto_wait_var.trace_add("write", lambda *_: self._apply_auto_wait())
        root.protocol("WM_DELETE_WINDOW", self.quit)
        root.after(POLL_MS, self._pump)
        self._apply(Scenario(), None)
        if path:
            self._load(Path(path))

    # ---------- 화면 만들기 ----------
    def _icon(self, name: str) -> tk.PhotoImage | str:
        """icons/<name>.png에 오른쪽 빈 칸(ICON_GAP)을 붙인 그림. 파일이 없으면 ''(글만 보임)."""
        if name not in self.icons:
            path = ICON_DIR / f"{name}.png"
            image: tk.PhotoImage | str = ""
            if path.is_file():
                source = tk.PhotoImage(file=str(path))
                image = tk.PhotoImage(width=source.width() + ICON_GAP, height=source.height())
                image.tk.call(image, "copy", source, "-to", 0, 0, "-compositingrule", "set")
            self.icons[name] = image
        return self.icons[name]

    def _button(self, parent, text: str, icon: str, command, **options) -> ttk.Button:
        return ttk.Button(parent, text=text, image=self._icon(icon), compound="left", command=command, **options)

    def _section(self, parent, text: str, icon: str, **options) -> ttk.LabelFrame:
        frame = ttk.LabelFrame(parent, **options)
        frame.configure(labelwidget=ttk.Label(frame, text=text, image=self._icon(icon), compound="left"))
        return frame

    def _build(self) -> None:
        root = self.root

        self.mini_bar = ttk.Frame(root, padding=(8, 6, 8, 2))      # 최소 기능 때만 보임
        self._button(self.mini_bar, "시나리오 열기", "folder_open", self.open).pack(side="left")
        self._button(self.mini_bar, "최대 기능", "open_in_full", lambda: self.set_mode(True)).pack(side="right")
        self.mini_label = ttk.Label(self.mini_bar, text="", image=self._icon("description"), compound="left")
        self.mini_label.pack(side="left", fill="x", expand=True, padx=(10, 8))

        bar = ttk.Frame(root, padding=(8, 6, 8, 2))
        bar.pack(fill="x")
        for text, icon, command in (("새로", "note_add", self.new), ("열기", "folder_open", self.open),
                                    ("저장", "save", self.save),
                                    ("다른 이름으로 저장", "drive_file_rename_outline", self.save_as)):
            self._button(bar, text, icon, command).pack(side="left", padx=(0, 4))
        ttk.Label(bar, text="이름").pack(side="left", padx=(14, 4))
        ttk.Entry(bar, textvariable=self.name_var, width=20).pack(side="left")
        self._button(bar, "최소 기능", "close_fullscreen", lambda: self.set_mode(False)).pack(side="right", padx=(8, 0))
        ttk.Label(bar, text="시작 주소").pack(side="left", padx=(14, 4))
        ttk.Entry(bar, textvariable=self.url_var).pack(side="left", fill="x", expand=True)

        row = ttk.Frame(root, padding=(8, 2, 8, 4))
        row.pack(fill="x")
        ttk.Label(row, text="브라우저").pack(side="left")
        ttk.Combobox(row, textvariable=self.browser_var, values=("edge", "chrome"), width=7,
                     state="readonly").pack(side="left", padx=4)
        ttk.Label(row, text="드라이버").pack(side="left", padx=(14, 4))
        ttk.Entry(row, textvariable=self.driver_var, width=44).pack(side="left")
        self._button(row, "찾기", "search", self.pick_driver).pack(side="left", padx=4)
        ttk.Checkbutton(row, text="로그인 유지(프로필)", variable=self.profile_var).pack(side="left", padx=(14, 4))
        ttk.Label(row, text="기다림(초)").pack(side="left", padx=(14, 4))
        ttk.Spinbox(row, from_=1, to=600, textvariable=self.timeout_var, width=5).pack(side="left")

        frame = record_box = self._section(root, "녹화", "videocam", padding=(8, 4))
        frame.pack(fill="x", padx=8, pady=(2, 4))
        rec = ttk.Frame(frame)
        rec.pack(fill="x")
        self.btn_browser = self._button(rec, "브라우저 열기", "language", self.toggle_browser)
        self.btn_browser.pack(side="left")
        self.btn_record = self._button(rec, "녹화 시작", "fiber_manual_record", self.toggle_record)
        self.btn_record.pack(side="left", padx=4)
        ttk.Checkbutton(rec, text="시간 자동", variable=self.auto_wait_var).pack(side="left", padx=(2, 0))
        self.rec_label = tk.Label(rec, text="", width=12, anchor="w")
        self.rec_label.pack(side="left", padx=(4, 6))
        address_label = ttk.Label(rec, text="주소")
        address = ttk.Entry(rec, textvariable=self.address_var, width=12)
        address.bind("<Return>", lambda e: self.go())
        self.rec_buttons = [self.btn_record]
        for text, icon, command in (("이동", "keyboard_return", self.go),
                                    ("뒤로", "arrow_back", lambda: self._rec(lambda r: r.back())),
                                    ("앞으로", "arrow_forward", lambda: self._rec(lambda r: r.forward())),
                                    ("새로고침", "refresh", lambda: self._rec(lambda r: r.refresh()))):
            self.rec_buttons.append(self._button(rec, text, icon, command, width=0))
        for button in reversed(self.rec_buttons[1:]):     # 단추를 먼저 자리 잡고, 창이 좁으면 주소 칸이 줄어듦
            button.pack(side="right", padx=(2, 0))
        address_label.pack(side="left")
        address.pack(side="left", fill="x", expand=True, padx=(4, 2))
        line = ttk.Frame(frame)
        line.pack(fill="x", pady=(4, 0))
        ttk.Label(line, text="캡처", image=self._icon("photo_camera"), compound="left").pack(side="left", padx=(0, 4))
        for text, icon, mode in (("요소", "crop_free", "element"), ("여러 요소", "filter_none", "multi"),
                                 ("영역", "crop", "region"), ("고르기 끝", "done", "done")):
            button = self._button(line, text, icon, lambda m=mode: self.pick(m), width=0)
            button.pack(side="left", padx=1)
            self.rec_buttons.append(button)
        ttk.Separator(line, orient="vertical").pack(side="left", fill="y", padx=10)
        self._button(line, "시간지연 넣기", "timer", self.add_pause).pack(side="left", padx=(0, 2))
        self._button(line, "엑셀 글 넣기", "text_fields", self.add_excel_text).pack(side="left", padx=(0, 2))
        self._button(line, "엑셀 저장 넣기", "table_view", self.add_save_excel).pack(side="left")
        pick_label = ttk.Label(root, textvariable=self.pick_var, foreground="#1565c0", padding=(12, 0))
        pick_label.pack(fill="x")

        vertical = ttk.PanedWindow(root, orient="vertical")
        vertical.pack(fill="both", expand=True, padx=8, pady=(2, 8))
        pane = ttk.PanedWindow(vertical, orient="horizontal")
        vertical.add(pane, weight=4)
        left, right = ttk.Frame(pane), ttk.Frame(pane, padding=(8, 0, 0, 0))
        pane.add(left, weight=4)
        pane.add(right, weight=1)

        self.notebook = ttk.Notebook(left)
        self.trees: dict[str, ttk.Treeview] = {}
        for key, title in TABS:
            frame = ttk.Frame(self.notebook)
            tab_icon = self._icon("settings" if key == "setup" else "repeat")
            tree = ttk.Treeview(frame, columns=[c[0] for c in COLUMNS], show="headings", selectmode="extended")
            for column, heading, width in COLUMNS:
                tree.heading(column, text=heading)
                tree.column(column, width=width, stretch=column in ("target", "value"), anchor="w")
            tree.tag_configure("off", foreground="#9e9e9e")
            scroll = ttk.Scrollbar(frame, orient="vertical", command=tree.yview)
            tree.configure(yscrollcommand=scroll.set)
            tree.pack(side="left", fill="both", expand=True)
            scroll.pack(side="right", fill="y")
            tree.bind("<<TreeviewSelect>>", lambda e, k=key: self._load_editor(k))
            tree.bind("<Delete>", lambda e: self.delete_steps())
            self.notebook.add(frame, text=title, image=tab_icon, compound="left")
            self.trees[key] = tree
        self.notebook.bind("<<NotebookTabChanged>>", lambda e: self._load_editor(self._key()))
        self.menus: dict[str, tk.Menu] = {}
        clicks = ("<Button-3>", "<Button-2>", "<Control-Button-1>") if sys.platform == "darwin" else ("<Button-3>",)
        for key, _ in TABS:
            menu = tk.Menu(root, tearoff=0)
            if key == "setup":
                menu.add_command(label=COPY_TO_EACH, command=self.copy_to_each, image=self._icon("content_copy"),
                                 compound="left")
            menu.add_command(label=UNIFY_PAUSE, command=self.unify_pause, image=self._icon("timer"), compound="left")
            self.menus[key] = menu
            for sequence in clicks:
                self.trees[key].bind(sequence, lambda e, k=key: self._context_menu(k, e))

        steps = ttk.Frame(left, padding=(0, 6, 0, 2))
        buttons = [self._button(steps, text, icon, command, width=0)
                   for text, icon, command in (("단계 더하기", "add", self.add_step), ("지우기", "delete", self.delete_steps),
                                               ("위로", "arrow_upward", lambda: self.move(-1)),
                                               ("아래로", "arrow_downward", lambda: self.move(1)),
                                               ("켜기·끄기", "toggle_on", self.toggle_steps),
                                               ("찾아 바꾸기", "find_replace", self.find_replace))]
        self.btn_test = self._button(steps, "고른 단계 시험", "playlist_play", self.test_steps, width=0)
        buttons.append(self.btn_test)
        for column, button in enumerate(buttons):        # 글 폭만큼 잡고 남는 폭은 고르게 나눔
            button.grid(row=0, column=column, sticky="ew", padx=(0 if column == 0 else 2, 0))
            steps.columnconfigure(column, weight=1)
        self.rec_buttons.append(self.btn_test)

        editor = self._section(left, "고른 단계", "edit", padding=(8, 4))
        editor.pack(side="bottom", fill="x")            # 아래 칸부터 자리 잡고, 창이 낮으면 단계 표가 줄어듦
        steps.pack(side="bottom", fill="x")
        self.notebook.pack(fill="both", expand=True)
        editor.columnconfigure(3, weight=1)
        ttk.Label(editor, text="명령").grid(row=0, column=0, sticky="w")
        self.ed_command = ttk.Combobox(editor, values=ALL_COMMANDS, width=26)
        self.ed_command.grid(row=0, column=1, sticky="w", padx=(4, 12))
        ttk.Label(editor, text="대상").grid(row=0, column=2, sticky="w")
        self.ed_target = ttk.Combobox(editor)
        self.ed_target.grid(row=0, column=3, sticky="ew", padx=4)
        ttk.Label(editor, text="값").grid(row=1, column=0, sticky="nw", pady=(4, 0))
        self.ed_value = tk.Text(editor, height=3, wrap="none", undo=True)
        self.ed_value.grid(row=1, column=1, columnspan=3, sticky="ew", padx=4, pady=(4, 0))
        ttk.Label(editor, text="설명").grid(row=2, column=0, sticky="w", pady=(4, 0))
        self.ed_comment = ttk.Entry(editor)
        self.ed_comment.grid(row=2, column=1, columnspan=2, sticky="ew", padx=(4, 12), pady=(4, 0))
        self._button(editor, "적용", "check", self.apply_edit).grid(row=2, column=3, sticky="e", padx=4, pady=(4, 0))
        for widget in (self.ed_command, self.ed_target, self.ed_comment):
            widget.bind("<Return>", lambda e: self.apply_edit())
        self.ed_value.bind("<Control-Return>", lambda e: (self.apply_edit(), "break")[1])

        status = ttk.Label(right, textvariable=self.status_var, padding=(0, 6, 0, 0), wraplength=360)
        status.pack(side="bottom", fill="x")           # 아래 칸부터 자리 잡고, 창이 낮으면 테이블 목록이 줄어듦
        tables = self._section(right, "테이블 목록(한 줄에 하나)", "list", padding=(6, 4))
        top = ttk.Frame(tables)
        top.pack(fill="x")
        self._button(top, "파일 열기", "folder_open", self.load_tables).pack(side="left")
        self.tables_count = ttk.Label(top, text="")
        self.tables_count.pack(side="left", padx=8)
        self.tables_text = tk.Text(tables, height=12, width=48, undo=True)    # 오른쪽 칸 폭(실행 단추 두 칸)이 이 폭으로 잡힘
        self.tables_text.pack(fill="both", expand=True, pady=(4, 0))
        self.tables_text.bind("<<Modified>>", self._tables_modified)

        excel = self._section(right, "증적 엑셀(있으면 아래 줄에 더함)", "table_view", padding=(6, 4))
        excel_entry = ttk.Entry(excel, textvariable=self.excel_var, width=10)
        self._button(excel, "찾기", "search", self.pick_excel, width=0).pack(side="right", padx=(4, 0))
        excel_entry.pack(side="left", fill="x", expand=True)

        run = ttk.Frame(right, padding=(0, 8, 0, 0))
        self.btn_run = self._button(run, "시작", "play_arrow", self.run, width=0)
        self.btn_stop = self._button(run, "멈춤", "stop", self.stop_run, width=0)
        self.btn_excel = self._button(run, "증적 엑셀 열기", "description", lambda: self._open_result("excel"), width=0)
        self.btn_folder = self._button(run, "결과 폴더 열기", "folder", lambda: self._open_result("folder"), width=0)
        run.columnconfigure((0, 1), weight=1, uniform="run")     # 두 줄 두 칸, 같은 폭
        for index, button in enumerate((self.btn_run, self.btn_stop, self.btn_excel, self.btn_folder)):
            button.grid(row=index // 2, column=index % 2, sticky="ew", padx=(0, 2) if index % 2 == 0 else (2, 0),
                        pady=(0, 0) if index < 2 else (4, 0))
        run.pack(side="bottom", fill="x")
        excel.pack(side="bottom", fill="x", pady=(6, 0))
        tables.pack(fill="both", expand=True)

        logs = self._section(vertical, "진행 기록", "history", padding=(6, 4))
        vertical.add(logs, weight=1)
        self.log_text = tk.Text(logs, height=9, state="disabled", wrap="none")
        log_scroll = ttk.Scrollbar(logs, orient="vertical", command=self.log_text.yview)
        self.log_text.configure(yscrollcommand=log_scroll.set)
        self.log_text.pack(side="left", fill="both", expand=True)
        log_scroll.pack(side="right", fill="y")

        root.bind_all("<Control-s>", lambda e: self.save())
        self.vertical, self.pane, self.left, self.right = vertical, pane, left, right
        self.right_width: int | None = None                # 최대 기능 때 테이블 목록 칸 폭(처음은 바라는 폭)
        self.full_widgets = {widget: _pack_options(widget, vertical) for widget in (bar, row, record_box, pick_label)}
        self.full_widgets[excel] = _pack_options(excel, tables)
        self.set_mode(False)
        self._controls()

    # ---------- 공통 ----------
    def _post(self, *item) -> None:
        self.events.put(item)

    def _pump(self) -> None:
        try:
            while True:
                item = self.events.get_nowait()
                try:
                    if item[0] == "log":
                        self.log(item[1])
                    elif item[0] == "rec":
                        self._on_recorder(*item[1:])
                    elif item[0] == "call":
                        item[1]()
                except Exception as exc:
                    self.log(f"[오류] 화면 처리: {type(exc).__name__}: {exc}")
        except queue.Empty:
            pass
        self.root.after(POLL_MS, self._pump)

    def _spawn(self, work, on_error=None) -> None:
        def run():
            try:
                work()
            except Exception as exc:
                self._post("log", f"[오류] {type(exc).__name__}: {str(exc).strip().splitlines()[0] if str(exc).strip() else ''}")
                if on_error:
                    self._post("call", on_error)
        threading.Thread(target=run, daemon=True).start()

    def log(self, text: str) -> None:
        self.log_text.configure(state="normal")
        self.log_text.insert("end", f"{datetime.now():%H:%M:%S} {text}\n")
        lines = int(self.log_text.index("end-1c").split(".")[0])
        if lines > 5000:
            self.log_text.delete("1.0", f"{lines - 5000}.0")
        self.log_text.see("end")
        self.log_text.configure(state="disabled")

    def _changed(self) -> None:
        if self.loading:
            return
        self.dirty = True
        self._title()

    def _title(self) -> None:
        name = self.name_var.get() or "새 시나리오"
        where = f"  ({self.path})" if self.path else ""
        self.root.title(f"ig-timesnap {VERSION_LABEL} - {name}{' *' if self.dirty else ''}{where}")
        opened = self.path or any(self.steps.values())
        self.mini_label.configure(text=f"{name}{' *' if self.dirty else ''}{where}" if opened else "시나리오를 여세요")

    def _controls(self) -> None:
        alive = self.recorder is not None
        running = self.run_thread is not None
        for button in self.rec_buttons:
            button.configure(state="normal" if alive else "disabled")
        self.btn_browser.configure(text="브라우저 닫기" if alive else ("여는 중…" if self.opening else "브라우저 열기"),
                                   state="disabled" if self.opening else "normal")
        self.btn_record.configure(text="녹화 멈춤" if self.recording else "녹화 시작",
                                  image=self._icon("stop" if self.recording else "fiber_manual_record"))
        if alive and self.recording:
            self.rec_label.configure(text="● 녹화 중", fg="#c62828")
        else:
            self.rec_label.configure(text="브라우저 열림" if alive else "브라우저 닫힘", fg="#616161")
        self.btn_run.configure(state="disabled" if running else "normal")
        self.btn_stop.configure(state="normal" if running else "disabled")
        outcome = self.outcome
        self.btn_excel.configure(state="normal" if outcome and outcome.excel else "disabled")
        self.btn_folder.configure(state="normal" if outcome and outcome.out_dir else "disabled")

    def set_mode(self, full: bool) -> None:
        """최소 기능(시나리오 열기·테이블 목록·시작·진행 기록) ↔ 최대 기능(녹화·편집·설정까지). 창 크기는 모드마다 기억."""
        if full == self.full_mode:
            return
        root = self.root
        if self.full_mode is not None and root.state() == "normal":
            self.sizes[self.full_mode] = (root.winfo_width(), root.winfo_height())
        if self.full_mode:
            self.right_width = self.right.winfo_width()
        self.full_mode = full
        for widget in (self.mini_bar, *self.full_widgets):
            widget.pack_forget()
        if full:
            for widget, options in self.full_widgets.items():
                widget.pack(**options)
            # 단계 표 칸을 넣으면 그 칸이 바라는 폭을 다 가져가 테이블 목록이 좁아지므로, 오른쪽 폭을 먼저 정하고
            # 창이 넓어지며 생기는 폭은 단계 표 쪽(weight)으로만 가게 한다
            self.pane.insert(0, self.left, weight=1)
            self.pane.pane(self.right, weight=0)
            root.update_idletasks()
            want = self.right_width or self.right.winfo_reqwidth()
            self.pane.sashpos(0, max(0, self.pane.sashpos(0) + self.right.winfo_width() - want))
        else:
            self.mini_bar.pack(fill="x", before=self.vertical)
            self.pane.forget(self.left)
            self.pane.pane(self.right, weight=1)
        root.minsize(*MIN_SIZES[full])
        if root.state() == "normal":                     # 최대화한 창은 크기를 그대로 둠
            root.geometry("{}x{}".format(*self.sizes[full]))

    def _key(self) -> str:
        return TABS[self.notebook.index("current")][0]

    def _tables(self) -> list[str]:
        return cli.parse_tables(self.tables_text.get("1.0", "end-1c"))

    def _tables_modified(self, event=None) -> None:
        if not self.tables_text.edit_modified():
            return
        self.tables_text.edit_modified(False)
        self.tables_count.configure(text=f"{len(self._tables())}개")
        if self.full_mode:                              # 최소 기능에서 고친 목록은 그 실행에만 쓰고 저장하지 않음
            self._changed()

    def _all_steps(self) -> list[Command]:
        return [c for key, _ in TABS for c in self.steps[key]]

    def _absolute(self, text: str) -> str:
        if "://" in text or text.lower().startswith(("about:", "data:")):
            return text
        if not text.startswith((".", "/")) and HOST.match(text):
            return _with_scheme(text)
        base = _with_scheme(self.url_var.get().strip())
        if not base:
            raise ValueError(f"상대 주소 {text}인데 시작 주소가 없음")
        return urljoin(base.rstrip("/") + "/", text.lstrip("/"))

    # ---------- 단계 표 ----------
    def _selected(self, key: str | None = None) -> list[int]:
        return sorted(int(i) for i in self.trees[key or self._key()].selection())

    def _refresh(self, key: str, select: list[int] | int | None = None) -> None:
        tree, steps = self.trees[key], self.steps[key]
        tree.delete(*tree.get_children())
        for index, command in enumerate(steps):
            name = command.command + (f"  ↗{command.window_handle_name}" if command.opens_window else "")
            tree.insert("", "end", iid=str(index), tags=() if command.enabled else ("off",),
                        values=(index + 1, name, _one_line(command.target), _one_line(command.value),
                                _one_line(command.comment)))
        title = dict(TABS)[key]
        self.notebook.tab([k for k, _ in TABS].index(key), text=f"{title}  {len(steps)}")
        if isinstance(select, int):
            select = [select]
        select = [i for i in (select or []) if 0 <= i < len(steps)]
        if select:
            tree.selection_set([str(i) for i in select])
            tree.see(str(select[-1]))
        else:
            self._load_editor(key)

    def _insert(self, command: Command, key: str | None = None) -> None:
        key = key or self._key()
        selected = self._selected(key)
        index = selected[-1] + 1 if selected else len(self.steps[key])
        self.steps[key].insert(index, command)
        self._refresh(key, index)
        self._changed()

    def _where(self, command: Command) -> tuple[str, int] | None:
        for key, _ in TABS:
            for index, candidate in enumerate(self.steps[key]):
                if candidate is command:
                    return key, index
        return None

    def _load_editor(self, key: str) -> None:
        if key != self._key():
            return
        selected = self._selected(key)
        command = self.steps[key][selected[-1]] if selected else None
        self.ed_command.set(command.command if command else "")
        self.ed_target.configure(values=list(command.targets) if command else [])
        self.ed_target.set(command.target if command else "")
        self.ed_value.delete("1.0", "end")
        self.ed_value.insert("1.0", command.value if command else "")
        self.ed_comment.delete(0, "end")
        self.ed_comment.insert(0, command.comment if command else "")

    def apply_edit(self) -> None:
        key, selected = self._key(), self._selected()
        if not selected:
            return
        index = selected[-1]
        command = self.steps[key][index]
        command.command = self.ed_command.get().strip() or command.command
        command.target = self.ed_target.get()
        command.value = self.ed_value.get("1.0", "end-1c")
        command.comment = self.ed_comment.get()
        self._refresh(key, index)
        self._changed()

    def add_step(self) -> None:
        self._insert(Command("click"))
        self.ed_command.focus_set()

    def delete_steps(self) -> None:
        key, selected = self._key(), self._selected()
        if not selected:
            return
        for index in reversed(selected):
            del self.steps[key][index]
        self._refresh(key, min(selected[0], len(self.steps[key]) - 1))
        self._changed()

    def move(self, delta: int) -> None:
        key, selected = self._key(), self._selected()
        steps = self.steps[key]
        if not selected or (delta < 0 and selected[0] == 0) or (delta > 0 and selected[-1] == len(steps) - 1):
            return
        for index in (selected if delta < 0 else reversed(selected)):
            steps[index], steps[index + delta] = steps[index + delta], steps[index]
        self._refresh(key, [i + delta for i in selected])
        self._changed()

    def toggle_steps(self) -> None:
        key, selected = self._key(), self._selected()
        for index in selected:
            command = self.steps[key][index]
            command.command = command.name if not command.enabled else "//" + command.command
        self._refresh(key, selected)
        self._changed()

    def _pauses(self, key: str) -> list[Command]:
        return [self.steps[key][i] for i in self._selected(key) if self.steps[key][i].name == "pause"]

    def _context_menu(self, key: str, event) -> str:
        tree, menu = self.trees[key], self.menus[key]
        row = tree.identify_row(event.y)
        if row and row not in tree.selection():       # 고르지 않은 줄에서 누르면 그 줄만 고름
            tree.selection_set(row)
        usable = {COPY_TO_EACH: bool(tree.selection()), UNIFY_PAUSE: bool(self._pauses(key))}
        for index in range(menu.index("end") + 1):
            menu.entryconfigure(index, state="normal" if usable[menu.entrycget(index, "label")] else "disabled")
        try:
            menu.tk_popup(event.x_root, event.y_root)
        finally:
            menu.grab_release()
        return "break"

    def unify_pause(self) -> None:
        key = self._key()
        pauses = self._pauses(key)
        if not pauses:
            return
        try:
            first = float(pauses[0].value) / 1000
        except ValueError:
            first = 1.0
        seconds = simpledialog.askfloat(UNIFY_PAUSE, f"고른 단계의 pause {len(pauses)}개를 몇 초로 맞출까요?",
                                        initialvalue=f"{first:g}", minvalue=0.1, maxvalue=3600, parent=self.root)
        if seconds is None:
            return
        ms = int(round(seconds * 1000))
        for command in pauses:
            command.value = str(ms)
            command.comment = PAUSE_NOTE.sub(f"{seconds:g}초 기다림", command.comment)
        self._refresh(key, self._selected(key))
        self._changed()
        self.log(f"대기시간 통일: pause {len(pauses)}개를 {seconds:g}초(값 = {ms}밀리초)로")

    def copy_to_each(self) -> None:
        selected = self._selected("setup")
        if not selected:
            return
        copies = [copy.deepcopy(self.steps["setup"][i]) for i in selected]
        target = self._selected("each")
        index = target[-1] + 1 if target else len(self.steps["each"])
        self.steps["each"][index:index] = copies
        self.notebook.select([k for k, _ in TABS].index("each"))
        self._refresh("each", list(range(index, index + len(copies))))
        self._changed()
        self.log(f"준비 단계 {len(copies)}개를 테이블마다 {index + 1}번부터 복사함")

    def add_pause(self) -> None:
        seconds = simpledialog.askfloat("시간지연", "몇 초 기다릴까요?", initialvalue=3, minvalue=0.1, maxvalue=3600,
                                        parent=self.root)
        if seconds is None:
            return
        ms = int(round(seconds * 1000))
        self._insert(Command("pause", "", str(ms), comment=f"{seconds:g}초 기다림"))
        self.log(f"시간지연 단계를 넣음: {seconds:g}초(pause, 값 = {ms}밀리초)")

    def add_excel_text(self) -> None:
        column = simpledialog.askstring("엑셀 글", "증적 엑셀 열 이름", initialvalue="테이블명", parent=self.root)
        if not column or not column.strip():
            return
        text = simpledialog.askstring("엑셀 글", f"'{column.strip()}' 칸에 넣을 글", initialvalue="${table}", parent=self.root)
        if text is None:
            return
        self._insert(Command("excelText", column.strip(), text))
        self.log(f"엑셀 글 단계를 넣음: 열 '{column.strip()}' = {text}(excelText, 엑셀 저장 때 한 줄에 들어감)")

    def add_save_excel(self) -> None:
        self._insert(Command("saveExcel"))
        self.log("엑셀 저장 단계를 넣음: 그때까지의 엑셀 글·캡처(값 = 열 이름)를 한 줄로(대상 = 시트 이름, 비우면 증적)")

    def find_replace(self) -> None:
        window = tk.Toplevel(self.root)
        window.title("찾아 바꾸기")
        window.transient(self.root)
        window.resizable(False, False)
        find, replace, scope = tk.StringVar(), tk.StringVar(value="${table}"), tk.StringVar(value="each")
        frame = ttk.Frame(window, padding=12)
        frame.pack(fill="both")
        ttk.Label(frame, text="찾을 글").grid(row=0, column=0, sticky="w")
        entry = ttk.Entry(frame, textvariable=find, width=36)
        entry.grid(row=0, column=1, pady=2)
        ttk.Label(frame, text="바꿀 글").grid(row=1, column=0, sticky="w")
        ttk.Entry(frame, textvariable=replace, width=36).grid(row=1, column=1, pady=2)
        ttk.Label(frame, text="범위").grid(row=2, column=0, sticky="w")
        scopes = ttk.Frame(frame)
        scopes.grid(row=2, column=1, sticky="w")
        for text, value in (("테이블마다", "each"), ("준비", "setup"), ("둘 다", "all")):
            ttk.Radiobutton(scopes, text=text, value=value, variable=scope).pack(side="left", padx=(0, 8))
        result = ttk.Label(frame, text="대상·값·설명·다른 찾기 표현에서 바꿈")
        result.grid(row=3, column=0, columnspan=2, sticky="w", pady=(6, 0))

        def run() -> None:
            text, new = find.get(), replace.get()
            if not text:
                return
            keys = [k for k, _ in TABS] if scope.get() == "all" else [scope.get()]
            count = 0
            for key in keys:
                for command in self.steps[key]:
                    for attr in ("target", "value", "comment"):
                        old = getattr(command, attr)
                        count += old.count(text)
                        setattr(command, attr, old.replace(text, new))
                    command.targets = [t.replace(text, new) for t in command.targets]
                self._refresh(key, self._selected(key))
            if count:
                self._changed()
            result.configure(text=f"{count}곳 바꿈")
            self.log(f"찾아 바꾸기: {text!r} → {new!r} {count}곳")

        buttons = ttk.Frame(frame)
        buttons.grid(row=4, column=0, columnspan=2, sticky="e", pady=(8, 0))
        ttk.Button(buttons, text="모두 바꾸기", command=run).pack(side="left", padx=4)
        ttk.Button(buttons, text="닫기", command=window.destroy).pack(side="left")
        entry.focus_set()

    # ---------- 파일 ----------
    def _ask_unsaved(self) -> bool:
        """바뀐 내용이 있으면 저장할지 묻는다. 계속해도 되면 True."""
        if not self.dirty:
            return True
        answer = messagebox.askyesnocancel("저장", "바뀐 내용을 저장할까요?", parent=self.root)
        if answer is None:
            return False
        return self.save() if answer else True

    def new(self) -> None:
        if self._ask_unsaved():
            self._apply(Scenario(), None)

    def open(self) -> None:
        if not self._ask_unsaved():
            return
        path = filedialog.askopenfilename(parent=self.root, title="열기", filetypes=[
            ("시나리오·셀레늄 IDE", "*.json *.side"), ("시나리오", "*.json"), ("셀레늄 IDE", "*.side"), ("모든 파일", "*.*")])
        if path:
            self._load(Path(path))

    def _load(self, path: Path) -> None:
        try:
            if path.suffix.lower() == ".side":
                project = side.load(path)
                chosen = self._ask_side_tests(project)
                if chosen is None:
                    return
                self._apply(scenario.from_side(project, *chosen), None)
                self.dirty = True
                self._title()
                self.log(f".side 가져옴: {path} (준비 {chosen[0] or '없음'}, 테이블마다 {chosen[1]}). 시나리오로 저장하세요")
            else:
                self._apply(scenario.load(path), path)
                self.log(f"열기: {path}")
        except (ValueError, OSError, KeyError) as exc:
            messagebox.showerror("열기", f"열 수 없음: {exc}", parent=self.root)

    def _ask_side_tests(self, project: side.Project) -> tuple[str | None, str] | None:
        names = [t.name for t in project.tests]
        if not names:
            raise ValueError("테스트가 없는 .side")
        window = tk.Toplevel(self.root)
        window.title(".side 가져오기")
        window.transient(self.root)
        window.resizable(False, False)
        setup_var = tk.StringVar(value=names[0] if len(names) > 1 else NONE)
        each_var = tk.StringVar(value=names[-1])
        frame = ttk.Frame(window, padding=12)
        frame.pack(fill="both")
        ttk.Label(frame, text=f"{project.name}: 테스트 {len(names)}개").grid(row=0, column=0, columnspan=2, sticky="w")
        ttk.Label(frame, text="준비(한 번)").grid(row=1, column=0, sticky="w", pady=(8, 2))
        ttk.Combobox(frame, textvariable=setup_var, values=[NONE, *names], state="readonly",
                     width=30).grid(row=1, column=1, pady=(8, 2))
        ttk.Label(frame, text="테이블마다").grid(row=2, column=0, sticky="w")
        ttk.Combobox(frame, textvariable=each_var, values=names, state="readonly", width=30).grid(row=2, column=1)
        chosen: list = []

        def ok() -> None:
            chosen.append((None if setup_var.get() == NONE else setup_var.get(), each_var.get()))
            window.destroy()

        buttons = ttk.Frame(frame)
        buttons.grid(row=3, column=0, columnspan=2, sticky="e", pady=(10, 0))
        ttk.Button(buttons, text="가져오기", command=ok).pack(side="left", padx=4)
        ttk.Button(buttons, text="취소", command=window.destroy).pack(side="left")
        window.grab_set()
        self.root.wait_window(window)
        return chosen[0] if chosen else None

    def _apply(self, sc: Scenario, path: Path | None) -> None:
        self.loading = True
        try:
            settings = sc.settings or {}
            self.path = path
            self.name_var.set(sc.name)
            self.url_var.set(sc.url)
            self.browser_var.set(settings.get("browser") or "edge")
            self.driver_var.set(settings.get("driver") or "")
            self.profile_var.set(bool(settings.get("profile", True)))
            self.timeout_var.set(str(settings.get("timeout") or 10))
            self.excel_var.set(settings.get("excel") or "")
            self.tables_text.delete("1.0", "end")
            self.tables_text.insert("1.0", settings.get("tables") or "")
            self.tables_text.edit_modified(False)
            self.tables_count.configure(text=f"{len(self._tables())}개")
            self.steps = {"setup": list(sc.setup), "each": list(sc.each)}
            for key, _ in TABS:
                self._refresh(key)
        finally:
            self.loading = False
        self.dirty = False
        self._title()

    def _scenario(self) -> Scenario:
        try:
            timeout = float(self.timeout_var.get())
        except ValueError:
            timeout = 10.0
        return Scenario(name=self.name_var.get().strip() or "새 시나리오", url=_with_scheme(self.url_var.get().strip()),
                        setup=list(self.steps["setup"]), each=list(self.steps["each"]),
                        settings={"tables": self.tables_text.get("1.0", "end-1c"), "excel": self.excel_var.get().strip(),
                                  "browser": self.browser_var.get(), "driver": self.driver_var.get().strip(),
                                  "timeout": timeout, "profile": bool(self.profile_var.get())})

    def save(self) -> bool:
        if self.path is None:
            return self.save_as()
        try:
            scenario.save(self._scenario(), self.path)
        except OSError as exc:
            messagebox.showerror("저장", f"저장하지 못함: {exc}", parent=self.root)
            return False
        self.dirty = False
        self._title()
        self.log(f"저장: {self.path}")
        return True

    def save_as(self) -> bool:
        name = re.sub(r'[\\/:*?"<>|]+', "_", self.name_var.get().strip() or "새 시나리오")
        path = filedialog.asksaveasfilename(parent=self.root, title="다른 이름으로 저장", defaultextension=".json",
                                            initialfile=f"{name}.json", filetypes=[("시나리오", "*.json")])
        if not path:
            return False
        self.path = Path(path)
        return self.save()

    def pick_driver(self) -> None:
        types = [("드라이버", "*.exe"), ("모든 파일", "*.*")] if sys.platform == "win32" else [("모든 파일", "*")]
        path = filedialog.askopenfilename(parent=self.root, title="드라이버 찾기", filetypes=types)
        if path:
            self.driver_var.set(path)

    def pick_excel(self) -> None:
        path = filedialog.asksaveasfilename(parent=self.root, title="증적 엑셀", defaultextension=".xlsx",
                                            confirmoverwrite=False, filetypes=[("엑셀", "*.xlsx")])
        if path:
            self.excel_var.set(path)

    def load_tables(self) -> None:
        path = filedialog.askopenfilename(parent=self.root, title="테이블 목록", filetypes=[
            ("글 파일", "*.txt *.csv"), ("모든 파일", "*.*")])
        if not path:
            return
        try:
            text = Path(path).read_text(encoding="utf-8-sig")
        except UnicodeDecodeError:
            text = Path(path).read_text(encoding="cp949")
        self.tables_text.delete("1.0", "end")
        self.tables_text.insert("1.0", text)
        self.log(f"테이블 목록 {len(self._tables())}개: {path}")

    # ---------- 녹화 ----------
    def toggle_browser(self) -> None:
        if self.recorder is not None:
            self._close_browser()
            return
        url = _with_scheme(self.url_var.get().strip())
        if url != self.url_var.get().strip():
            self.url_var.set(url)
        browser, driver_path = self.browser_var.get(), self.driver_var.get().strip() or None
        profile = self._profile()
        token = object()
        self.rec_token, self.opening = token, True
        self._controls()
        self.log(f"브라우저 여는 중: {browser}{' (로그인 유지)' if profile else ''}")
        used = [int(m.group(1)) for c in self._all_steps() for m in [re.fullmatch(r"win(\d+)", c.window_handle_name)] if m]

        def work() -> None:
            recorder = Recorder.launch(browser, driver_path, profile,
                                       listener=lambda kind, data=None: self._post("rec", token, kind, data))
            try:
                recorder.window_count = max(used, default=0)
                recorder.start()
            except Exception:
                recorder.stop()
                raise
            opened = url
            if url:
                try:
                    recorder.navigate(url, record=False)
                except Exception as exc:
                    opened = ""
                    first = str(exc).strip().splitlines()[0] if str(exc).strip() else type(exc).__name__
                    self._post("log", f"[오류] 시작 주소로 가지 못함({url}): {first}. 주소를 고쳐 '이동'을 누르세요")
            self._post("call", lambda: self._browser_opened(recorder, token, opened))

        def failed() -> None:
            self.opening = False
            self._controls()
            self.log("브라우저 버전에 맞는 드라이버를 정하세요. 로그인 유지를 쓰면 같은 프로필 브라우저가 열려 있지 않아야 합니다")

        self._spawn(work, failed)

    def _browser_opened(self, recorder: Recorder, token, url: str) -> None:
        self.opening = False
        if token is not self.rec_token:
            self._spawn(recorder.stop)
            return
        self.recorder = recorder
        self._apply_auto_wait()
        self.log(f"브라우저 열림({recorder.driver_used}). '녹화 시작'을 누르고 브라우저에서 동작하세요")
        if url and not any(c.enabled and c.name == "open" for c in self.steps["setup"]):
            self.steps["setup"].insert(0, Command("open", url))
            self._refresh("setup", 0)
            self._changed()
            self.log("준비 첫 단계에 시작 주소 open을 넣음")
        self._controls()

    def _apply_auto_wait(self) -> None:
        if self.recorder is not None:
            self.recorder.auto_wait = bool(self.auto_wait_var.get())

    def _detach_browser(self) -> Recorder | None:
        recorder, self.recorder, self.rec_token, self.recording = self.recorder, None, None, False
        self.pick_var.set("")
        self._controls()
        return recorder

    def _close_browser(self) -> None:
        recorder = self._detach_browser()
        if recorder:
            self._spawn(recorder.stop)
            self.log("녹화 브라우저를 닫음")

    def _profile(self) -> str | None:
        from timesnap import driver as drivers

        return drivers.default_profile(self.browser_var.get()) if self.profile_var.get() else None

    def _rec(self, action) -> None:
        recorder = self.recorder
        if recorder is None:
            messagebox.showinfo("녹화", "먼저 '브라우저 열기'를 누르세요", parent=self.root)
            return
        self._spawn(lambda: action(recorder))

    def toggle_record(self) -> None:
        if self.recorder is None:
            return
        self.recording = not self.recording
        on = self.recording
        self._rec(lambda r: r.set_recording(on))
        self._controls()
        self.log(f"녹화 {'시작: 지금 탭(' + dict(TABS)[self._key()] + ')의 고른 단계 아래에 들어갑니다' if on else '멈춤'}")

    def go(self) -> None:
        text = self.address_var.get().strip()
        if not text:
            return
        try:
            url = self._absolute(text)
        except ValueError as exc:
            messagebox.showerror("이동", str(exc), parent=self.root)
            return
        target = url if url == _with_scheme(text) else text        # http://를 붙였으면 붙인 주소를 단계에 남김
        self._rec(lambda r: r.navigate(url, target=target))

    def pick(self, mode: str) -> None:
        self._rec(lambda r: r.pick(mode))
        self.pick_var.set({"element": "캡처 고르기: 브라우저에서 찍을 요소를 누르세요(↑ 상위 요소, Esc 취소)",
                           "multi": "캡처 고르기: 요소를 차례로 누른 뒤 Enter 또는 '고르기 끝'",
                           "region": "캡처 고르기: 브라우저에서 끌어서 영역을 고르세요",
                           "done": ""}[mode])

    def _on_recorder(self, token, kind: str, data) -> None:
        if token is not self.rec_token:
            return
        if kind == "add":
            self._insert(data)
        elif kind == "change":
            where = self._where(data)
            if where:
                self._refresh(where[0], self._selected(where[0]))
                self._changed()
        elif kind == "remove":
            where = self._where(data)
            if where:
                del self.steps[where[0]][where[1]]
                self._refresh(where[0], where[1] - 1)        # 지운 줄 바로 위를 골라 넣는 자리를 지킨다
                self._changed()
        elif kind == "pickend":
            self.pick_var.set("")
        elif kind == "closed":
            self.recorder, self.rec_token, self.recording = None, None, False
            self.pick_var.set("")
            self.log("녹화 브라우저가 닫힘")
            self._controls()
        elif kind == "error":
            self.log(str(data))

    def test_steps(self) -> None:
        recorder = self.recorder
        key, selected = self._key(), self._selected()
        if recorder is None or not selected:
            messagebox.showinfo("시험", "브라우저를 열고 시험할 단계를 고르세요", parent=self.root)
            return
        commands = [self.steps[key][i] for i in selected if self.steps[key][i].name != "saveExcel"]
        variables = {}
        tables = self._tables()
        if tables:
            variables["table"] = tables[0]
        if any("${password}" in c.target + c.value for c in commands):
            password = self._password()
            if password is None:
                return
            variables["password"] = password
        try:
            timeout = float(self.timeout_var.get())
        except ValueError:
            timeout = 10.0
        base = _with_scheme(self.url_var.get().strip())
        log = lambda text: self._post("log", text)
        log(f"고른 단계 {len(commands)}개 시험{' (${table} = ' + tables[0] + ')' if tables else ''}")

        def work() -> None:
            with recorder.paused() as driver:
                runner = Runner(driver, base, Path(tempfile.mkdtemp(prefix="timesnap_test_")), "none", timeout, log=log)
                result = runner.run_test(0, Test(id="test", name="시험", commands=commands), variables)
            log(f"시험 끝: {result.status}")

        self._spawn(work)

    # ---------- 실행 ----------
    def _password(self) -> str | None:
        if os.environ.get("TIMESNAP_PASSWORD"):
            return os.environ["TIMESNAP_PASSWORD"]
        return simpledialog.askstring("비밀번호", "${password}에 넣을 비밀번호(저장하지 않음)", show="*", parent=self.root)

    def run(self) -> None:
        if self.run_thread is not None:
            return
        if not any(c.enabled for c in self._all_steps()):
            messagebox.showinfo("실행", "단계가 없습니다", parent=self.root)
            return
        if self.path is None or self.dirty:
            if not messagebox.askyesno("실행", "실행하려면 시나리오를 저장해야 합니다. 저장하고 실행할까요?", parent=self.root):
                return
            if not self.save():
                return
        tables = self._tables()
        if tables:
            preview = "\n".join(tables[:10]) + (f"\n… 외 {len(tables) - 10}개" if len(tables) > 10 else "")
            if not messagebox.askyesno("실행", f"테이블 {len(tables)}개에 대해 실행합니다.\n\n{preview}\n\n진행할까요?",
                                       parent=self.root):
                return
        elif any("${table}" in c.target + c.value for c in self.steps["each"]):
            if not messagebox.askyesno("실행", "테이블 목록이 비어 있어 '테이블마다' 단계를 ${table} 없이 한 번 돕니다. 진행할까요?",
                                       parent=self.root):
                return
        password = None
        if any("${password}" in c.target + c.value for c in self._all_steps()):
            password = self._password()
            if password is None:
                return
        recorder = None
        if self.recorder is not None and self.profile_var.get():
            recorder = self._detach_browser()
            self.log("같은 프로필은 한 브라우저만 쓸 수 있어 녹화 브라우저를 닫고 실행함")
        try:
            timeout = float(self.timeout_var.get())
        except ValueError:
            timeout = 10.0
        sc = self._scenario()
        sc.setup, sc.each = self.steps["setup"], self.steps["each"]    # 화면의 목록 그대로: 실행 중 고친 것이 반영됨
        stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        safe = re.sub(r'[\\/:*?"<>|\s]+', "_", sc.name).strip("_") or "timesnap"
        args = argparse.Namespace(side=str(self.path), tables=tables or None, excel=self.excel_var.get().strip() or None,
                                  suite=None, test=None, setup=None, each=None, browser=self.browser_var.get(),
                                  driver=self.driver_var.get().strip() or None,
                                  profile="default" if self.profile_var.get() else None, headless=False, window=None,
                                  base_url=_with_scheme(self.url_var.get().strip()) or None, capture=None, timeout=timeout,
                                  out=str(self.path.parent / f"timesnap_{safe}_{stamp}"), password=password)
        log = lambda text: self._post("log", text)

        def work() -> None:
            outcome = None
            try:
                if recorder is not None:
                    recorder.stop()                     # 프로필 잠금이 풀린 뒤 실행 브라우저를 띄운다
                outcome = cli.execute(args, log=log, on_runner=lambda r: setattr(self, "runner", r), live=sc)
            except Exception as exc:
                log(f"[오류] {type(exc).__name__}: {exc}")
            self._post("call", lambda: self._run_done(outcome))

        self.outcome = None
        self.status_var.set("실행 중…")
        self.run_thread = threading.Thread(target=work, daemon=True)
        self.run_thread.start()
        self._controls()

    def stop_run(self) -> None:
        if self.runner is not None:
            self.runner.stop_requested = True
            self.log("멈춤 요청: 지금 단계가 끝나면 멈춥니다")

    def _run_done(self, outcome) -> None:
        self.run_thread, self.runner, self.outcome = None, None, outcome
        if outcome is None:
            self.status_var.set("실행하지 못함(진행 기록 확인)")
        elif outcome.code == 0:
            self.status_var.set("끝: 모두 성공")
        elif outcome.stopped:
            self.status_var.set("끝: 멈춤")
        else:
            self.status_var.set("끝: 실패가 있음(진행 기록·실행 기록 엑셀 확인)")
        self._controls()

    def _open_result(self, what: str) -> None:
        outcome = self.outcome
        path = (outcome.excel if what == "excel" else outcome.out_dir) if outcome else None
        if path and Path(path).exists():
            _open_path(Path(path))

    def quit(self) -> None:
        if self.run_thread is not None:
            messagebox.showinfo("닫기", "실행 중에는 닫을 수 없습니다. '멈춤'을 누르고 끝난 뒤 닫으세요", parent=self.root)
            return
        if not self._ask_unsaved():
            return
        recorder, self.recorder = self.recorder, None
        if recorder is not None:
            recorder.stop()
        self.root.destroy()


def main(path: str | None = None) -> int:
    if sys.platform == "win32":
        try:
            import ctypes

            ctypes.windll.shcore.SetProcessDpiAwareness(1)
        except Exception:
            pass
    root = tk.Tk()
    _set_icon(root)
    App(root, path)
    root.mainloop()
    return 0


def _set_icon(root: tk.Tk) -> None:
    """창 아이콘: 실행 파일 안 icon/(빌드 때 --add-data로 넣음), 소스로 돌 때는 저장소 dist/icon/(git 제외). 없으면 기본."""
    bundled = getattr(sys, "_MEIPASS", None)
    folder = Path(bundled) / "icon" if bundled else Path(__file__).resolve().parents[2] / "dist" / "icon"
    ico, png = folder / "timesnap.ico", folder / "timesnap.png"
    try:
        if sys.platform == "win32" and ico.is_file():
            root.iconbitmap(default=str(ico))
        elif png.is_file():
            root.icon_image = tk.PhotoImage(file=str(png))     # 참조를 남겨 둬야 그림이 지워지지 않음
            root.iconphoto(True, root.icon_image)
    except tk.TclError:
        pass
