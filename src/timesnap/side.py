# 수정일시: 2026-12-08 10:11
"""셀레늄 IDE 프로젝트 파일(.side, JSON) 읽기.

.side 구조(셀레늄 IDE 3·4): {"name", "url", "tests": [{"id", "name", "commands": [{"command", "target", "targets",
"value", "comment", "opensWindow", "windowHandleName", "windowTimeout"}]}], "suites": [{"name", "tests": [테스트 id]}]}.
명령 이름이 //로 시작하면 IDE에서 끈 명령이라 실행하지 않는다.
"""
from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path


@dataclass
class Command:
    command: str
    target: str = ""
    value: str = ""
    comment: str = ""
    targets: list[str] = field(default_factory=list)      # 녹화 때 함께 남은 다른 찾기 방법(첫 칸만)
    opens_window: bool = False
    window_handle_name: str = ""
    window_timeout_ms: int = 2000

    @property
    def enabled(self) -> bool:
        return not self.command.startswith("//")

    @property
    def name(self) -> str:
        return self.command.lstrip("/").strip()


@dataclass
class Test:
    id: str
    name: str
    commands: list[Command]


@dataclass
class Project:
    name: str
    url: str
    tests: list[Test]
    suites: dict[str, list[str]]       # 묶음 이름 → 테스트 id 목록
    path: Path


def parse_command(raw: dict) -> Command:
    targets = []
    for item in raw.get("targets") or []:
        locator = item[0] if isinstance(item, (list, tuple)) and item else item
        if isinstance(locator, str) and locator:
            targets.append(locator)
    return Command(command=str(raw.get("command") or ""), target=str(raw.get("target") or ""),
                   value=str(raw.get("value") or ""), comment=str(raw.get("comment") or ""), targets=targets,
                   opens_window=bool(raw.get("opensWindow")), window_handle_name=str(raw.get("windowHandleName") or ""),
                   window_timeout_ms=int(raw.get("windowTimeout") or 2000))


def load(path: str | Path) -> Project:
    path = Path(path)
    data = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(data, dict) or "tests" not in data:
        raise ValueError(f"셀레늄 IDE 프로젝트 파일(.side)이 아님: {path}")
    tests = [Test(id=str(t.get("id") or t.get("name")), name=str(t.get("name") or "test"),
                  commands=[parse_command(c) for c in t.get("commands") or []]) for t in data["tests"]]
    suites = {str(s.get("name") or "suite"): [str(i) for i in s.get("tests") or []] for s in data.get("suites") or []}
    return Project(name=str(data.get("name") or path.stem), url=str(data.get("url") or ""), tests=tests,
                   suites=suites, path=path)


def select_tests(project: Project, suite: str | None = None, names: list[str] | None = None) -> list[Test]:
    """돌릴 테스트. names를 주면 그 이름들(적은 순서), suite를 주면 그 묶음의 테스트, 둘 다 없으면 전부."""
    by_id = {t.id: t for t in project.tests}
    by_name = {t.name: t for t in project.tests}
    if names:
        missing = [n for n in names if n not in by_name]
        if missing:
            raise ValueError(f"테스트가 없음: {missing} (있는 테스트: {list(by_name)})")
        return [by_name[n] for n in names]
    if suite:
        if suite not in project.suites:
            raise ValueError(f"묶음(suite)이 없음: {suite} (있는 묶음: {list(project.suites)})")
        return [by_id[i] for i in project.suites[suite] if i in by_id]
    return list(project.tests)
