"""The only boundary through which shared code reaches OS APIs (contracts/platform-layer.md)."""

from dataclasses import dataclass
from datetime import datetime
from enum import Enum
from pathlib import Path
from typing import TYPE_CHECKING, Callable, Literal, Mapping, Protocol

from ..core.keyspec import KeyBinding
from ..core.menu_state import MenuState

if TYPE_CHECKING:
    import PIL.Image

PermissionName = Literal["screen_recording", "accessibility"]
HookMode = Literal["off", "register", "capture"]


class MenuItem(str, Enum):
    NEW_PROJECT = "new_project"
    START_CAPTURE = "start_capture"
    STOP_CAPTURE = "stop_capture"
    OPEN_LIST = "open_list"
    SETTINGS = "settings"
    ABOUT = "about"
    QUIT = "quit"


@dataclass(frozen=True)
class Press:
    kind: Literal["capture", "red"]
    hwnd_or_none: int | None
    cursor_xy: tuple[float, float]
    time: datetime


@dataclass(frozen=True)
class RawInput:
    kind: Literal["key", "mouse"]
    code: int
    is_down: bool
    modifiers_held: bool  # a modifier other than this input is held
    label: str


@dataclass
class CaptureResult:
    image: "PIL.Image.Image | None"  # shadow-free frame, no cursor
    scale: float
    cursor_in_image: tuple[int, int] | None
    error: str | None


class InputHook(Protocol):
    def start(self, on_press: Callable[[Press], None], on_register_event: Callable[[RawInput], None]) -> None: ...

    def set_mode(self, mode: HookMode, capture_key: KeyBinding | None, red_key: KeyBinding | None) -> None: ...

    def set_own_pids(self, pids: frozenset[int]) -> None: ...

    def stop(self) -> None: ...


class WindowCapturer(Protocol):
    def capture(self, press: Press) -> CaptureResult: ...


class TrayMenu(Protocol):
    def start(self, on_select: Callable[[MenuItem], None]) -> None: ...

    def update(self, state: MenuState, strings: Mapping[str, str]) -> None: ...

    def stop(self) -> None: ...


class Notifier(Protocol):
    def notify_failure(self, title: str, message: str) -> None: ...


class Permissions(Protocol):
    def status(self) -> dict[PermissionName, bool]: ...

    def open_settings(self, which: PermissionName) -> None: ...


class InstanceLock(Protocol):
    def acquire(self) -> bool: ...


class Paths(Protocol):
    def settings_dir(self) -> Path: ...

    def default_save_dir(self) -> Path: ...

    def open_in_file_manager(self, path: Path) -> None: ...


class FileOps(Protocol):
    def rename_noreplace(self, src: Path, dst: Path) -> None: ...

    def publish_noreplace(self, tmp: Path, final: Path) -> None: ...


class Platform(Protocol):
    os_name: str  # "win" | "mac", as stored in KeyBinding.os
    input: InputHook
    capturer: WindowCapturer
    tray: TrayMenu
    notifier: Notifier
    permissions: Permissions
    instance: InstanceLock
    paths: Paths
    fileops: FileOps


@dataclass
class PlatformBundle:
    os_name: str
    input: InputHook
    capturer: WindowCapturer
    tray: TrayMenu
    notifier: Notifier
    permissions: Permissions
    instance: InstanceLock
    paths: Paths
    fileops: FileOps
