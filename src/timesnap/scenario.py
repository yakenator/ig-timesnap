# 수정일시: 2026-12-08 10:11
"""시나리오 파일(.json). 화면에서 녹화·편집한 단계를 담는다.

{"format": "ig-timesnap/1", "name", "url"(시작 주소, 상대 주소의 기준),
 "setup": [단계],   처음 한 번(접속·화면 이동)
 "each": [단계],    테이블마다(${table})
 "settings": {"tables", "excel", "browser", "driver", "timeout", "profile"}}   화면 입력값(없어도 됨)
단계는 .side 명령과 같은 모양: {"command", "target", "targets", "value", "comment", "opensWindow", "windowHandleName"}.
"""
from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path

from timesnap import side
from timesnap.side import Command, Test

FORMAT = "ig-timesnap/1"


@dataclass
class Scenario:
    name: str = "새 시나리오"
    url: str = ""
    setup: list[Command] = field(default_factory=list)
    each: list[Command] = field(default_factory=list)
    settings: dict = field(default_factory=dict)
    path: Path | None = None

    def setup_test(self) -> Test:
        return Test(id="setup", name="준비", commands=self.setup)

    def each_test(self) -> Test:
        return Test(id="each", name="테이블마다", commands=self.each)


def command_json(command: Command) -> dict:
    data = {"command": command.command, "target": command.target, "value": command.value}
    if command.comment:
        data["comment"] = command.comment
    if command.targets:
        data["targets"] = list(command.targets)
    if command.opens_window:
        data.update(opensWindow=True, windowHandleName=command.window_handle_name,
                    windowTimeout=command.window_timeout_ms)
    return data


def is_scenario(path: str | Path) -> bool:
    return str(path).lower().endswith(".json")


def load(path: str | Path) -> Scenario:
    path = Path(path)
    data = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(data, dict) or data.get("format") != FORMAT:
        raise ValueError(f"ig-timesnap 시나리오 파일이 아님(format {FORMAT} 없음): {path}")
    return Scenario(name=str(data.get("name") or path.stem), url=str(data.get("url") or ""),
                    setup=[side.parse_command(c) for c in data.get("setup") or []],
                    each=[side.parse_command(c) for c in data.get("each") or []],
                    settings=dict(data.get("settings") or {}), path=path)


def save(scenario: Scenario, path: str | Path) -> Path:
    path = Path(path)
    data = {"format": FORMAT, "name": scenario.name, "url": scenario.url,
            "setup": [command_json(c) for c in scenario.setup], "each": [command_json(c) for c in scenario.each],
            "settings": scenario.settings}
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    scenario.path = path
    return path


def from_side(project: side.Project, setup_name: str | None, each_name: str) -> Scenario:
    """.side 가져오기: 고른 테스트를 준비·테이블마다 단계로."""
    tests = {t.name: t for t in project.tests}
    return Scenario(name=project.name, url=project.url,
                    setup=list(tests[setup_name].commands) if setup_name else [],
                    each=list(tests[each_name].commands))
