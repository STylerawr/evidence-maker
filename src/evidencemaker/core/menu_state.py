"""Enabled menu items and status line as a pure function of the app state (data-model.md "MenuState")."""

from dataclasses import dataclass, field
from typing import Any

from . import i18n

ITEMS = ("new_project", "start_capture", "stop_capture", "open_list", "settings", "about", "quit")


@dataclass
class AppState:
    setup_complete: bool = False
    settings: Any = None  # core.settings.Settings
    session: Any = None  # core.session.CaptureSession
    open_screen: str = "none"  # none | settings | new_project | list
    about_open: bool = False
    rename_open: bool = False
    export: str = "none"  # none | running | summary
    permissions: dict = field(default_factory=dict)  # Mac only

    @property
    def language(self) -> str:
        return self.settings.language if self.settings is not None else "en"


@dataclass(frozen=True)
class MenuState:
    status_lines: tuple[str, ...]
    enabled: dict


def _status_lines(state: AppState) -> tuple[str, ...]:
    lang = state.language
    session = state.session
    if session is None:
        project = state.settings.current_project if state.settings is not None else None
        return (i18n.t(lang, "status.idle_line", project=project or i18n.t(lang, "status.no_project")),)
    if session.shots == 1:
        first = i18n.t(lang, "status.capturing_one")
    else:
        first = i18n.t(lang, "status.capturing_many", shots=session.shots)
    if session.failed:
        first += i18n.t(lang, "status.failed_suffix", failed=session.failed)
    return (first, i18n.t(lang, "status.session_line", project=session.project.name, session=session.folder.name))


def menu_state(state: AppState) -> MenuState:
    idle = state.session is None
    setup = state.setup_complete
    screen = state.open_screen
    has_project = state.settings is not None and state.settings.current_project is not None
    enabled = {
        "new_project": idle and setup and screen in ("none", "new_project"),
        "start_capture": (idle and setup and has_project and screen not in ("settings", "new_project")
                          and not state.rename_open),
        "stop_capture": not idle,
        "open_list": setup and screen in ("none", "list"),
        "settings": idle and screen in ("none", "settings"),
        "about": True,
        "quit": True,
    }
    return MenuState(_status_lines(state), enabled)
