import itertools
from pathlib import Path
from types import SimpleNamespace

import pytest

from evidencemaker.core.menu_state import AppState, menu_state


def settings(project="P", language="en"):
    return SimpleNamespace(current_project=project, language=language)


def session(shots=0, failed=0):
    return SimpleNamespace(project=Path("/s/P"), folder=Path("/s/P/130612"), shots=shots, failed=failed)


ITEMS = ("new_project", "start_capture", "stop_capture", "open_list", "settings", "about", "quit")


@pytest.mark.parametrize("capturing, setup, project, screen, rename", list(itertools.product(
    [False, True], [False, True], [None, "P"], ["none", "settings", "new_project", "list"], [False, True])))
def test_enabled_flags_for_every_combination(capturing, setup, project, screen, rename):
    state = AppState(setup_complete=setup, settings=settings(project), session=session() if capturing else None,
                     open_screen=screen, rename_open=rename)
    idle = not capturing
    expected = {
        "new_project": idle and setup and screen in ("none", "new_project"),
        "start_capture": idle and setup and project is not None and screen not in ("settings", "new_project")
        and not rename,
        "stop_capture": capturing,
        "open_list": setup and screen in ("none", "list"),
        "settings": idle and screen in ("none", "settings"),
        "about": True,
        "quit": True,
    }
    result = menu_state(state)
    assert {item: result.enabled[item] for item in ITEMS} == expected


@pytest.mark.parametrize("state, lines", [
    (AppState(), ("Idle · No project",)),
    (AppState(settings=settings(None)), ("Idle · No project",)),
    (AppState(settings=settings()), ("Idle · P",)),
    (AppState(settings=settings(), session=session(0)), ("Capturing · 0 shots", "P / 130612")),
    (AppState(settings=settings(), session=session(1)), ("Capturing · 1 shot", "P / 130612")),
    (AppState(settings=settings(), session=session(12, 1)), ("Capturing · 12 shots (1 failed)", "P / 130612")),
    (AppState(settings=settings(None, "ja")), ("待機中 · 案件なし",)),
    (AppState(settings=settings(language="ja"), session=session(2, 3)), ("撮影中・2枚（失敗3）", "P / 130612")),
])
def test_status_lines(state, lines):
    assert menu_state(state).status_lines == lines
