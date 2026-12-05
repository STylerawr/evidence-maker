"""settings.json: load, validate and the save steps with rollback (contracts/settings-schema.md, FR-072)."""

import json
import os
import uuid
from dataclasses import dataclass, field, replace
from pathlib import Path

from . import fsops
from .keyspec import KeyBinding

FILE_NAME = "settings.json"
_PROBE_NAME = ".~evidencemaker-write-test"


@dataclass(frozen=True)
class Settings:
    save_dir: Path
    capture_key: KeyBinding | None = None
    red_circle_key: KeyBinding | None = None
    images_per_page: int = 2
    language: str = "en"
    current_project: str | None = None
    # A capture key saved on the other OS: unregistered here, but kept when the file is rewritten.
    foreign_capture_key: KeyBinding | None = field(default=None, compare=False)

    def project_path(self) -> Path | None:
        """The current project folder, resolved against ``save_dir`` at use time; only a direct child."""
        name = self.current_project
        if not name or name in (".", "..") or Path(name).name != name:
            return None
        return Path(self.save_dir) / name

    def to_json(self) -> dict:
        capture = self.capture_key or self.foreign_capture_key
        return {
            "schema_version": 1,
            "save_dir": str(self.save_dir),
            "capture_key": None if capture is None else capture.to_json(),
            "red_circle_key": None if self.red_circle_key is None else self.red_circle_key.to_json(),
            "images_per_page": self.images_per_page,
            "language": self.language,
            "current_project": self.current_project,
        }


class SaveError(Exception):
    """A rejected or failed save. ``cause`` is set only for failures that are logged (FR-092)."""

    def __init__(self, key: str, cause: Exception | None = None, target=None):
        super().__init__(key)
        self.key, self.cause, self.target = key, cause, target

    def message(self):
        if self.cause is None:
            return self.key
        reason = getattr(self.cause, "strerror", None) or str(self.cause)
        return {"key": self.key, "fields": {"reason": reason}}


def parse(data, os_name: str) -> Settings:
    """Validate parsed JSON against the schema; unknown fields are ignored. Raises ValueError."""
    required = ("schema_version", "save_dir", "capture_key", "red_circle_key", "images_per_page", "language",
                "current_project")
    if not isinstance(data, dict) or any(name not in data for name in required):
        raise ValueError("required fields are missing")
    if type(data["schema_version"]) is not int or data["schema_version"] != 1:
        raise ValueError("unsupported schema_version")
    if not isinstance(data["save_dir"], str) or not data["save_dir"]:
        raise ValueError("invalid save_dir")
    if type(data["images_per_page"]) is not int or data["images_per_page"] not in (1, 2, 3):
        raise ValueError("invalid images_per_page")
    if data["language"] not in ("en", "ja"):
        raise ValueError("invalid language")
    if data["current_project"] is not None and not isinstance(data["current_project"], str):
        raise ValueError("invalid current_project")
    capture = KeyBinding.from_json(data["capture_key"])
    red = None if data["red_circle_key"] is None else KeyBinding.from_json(data["red_circle_key"])
    # A binding made on the other OS counts as unregistered.
    foreign = None if capture.os == os_name else capture
    capture = capture if foreign is None else None
    red = red if red is not None and red.os == os_name else None
    return Settings(Path(data["save_dir"]), capture, red, data["images_per_page"], data["language"],
                    data["current_project"], foreign)


def load(settings_dir, os_name: str, errorlog) -> Settings | None:
    """None means initial setup is not complete. An unreadable file is logged and left in place."""
    path = Path(settings_dir) / FILE_NAME
    try:
        return parse(json.loads(path.read_text(encoding="utf-8")), os_name)
    except FileNotFoundError:
        return None
    except (OSError, ValueError, RecursionError) as error:
        errorlog.log_error("load_settings", path, error)
        return None


def write(settings: Settings, settings_dir) -> None:
    """Replace settings.json atomically (an app-owned file)."""
    folder = Path(settings_dir)
    folder.mkdir(parents=True, exist_ok=True)
    temporary = folder / f"{FILE_NAME}.tmp"
    try:
        temporary.write_text(json.dumps(settings.to_json(), ensure_ascii=False, indent=2), encoding="utf-8")
        os.replace(temporary, folder / FILE_NAME)
    except BaseException:
        try:
            temporary.unlink()
        except OSError:
            pass
        raise


def _probe_writable(folder: Path) -> None:
    path = folder / _PROBE_NAME
    if os.path.lexists(path):  # never overwrite a leftover
        path = folder / f"{_PROBE_NAME}-{uuid.uuid4().hex}"
    fsops.create_file_exclusive(path, b"")
    os.unlink(path)


def save(new: Settings, previous: Settings | None, settings_dir) -> Settings:
    """Run the FR-072 steps in order and return the settings as written."""
    if new.capture_key is None:
        raise SaveError("error.no_capture_key")
    if new.red_circle_key == new.capture_key:
        raise SaveError("reason.same_as_other_key")
    save_dir = Path(new.save_dir)
    created: list[Path] = []
    step = "error.cannot_create_save_dir"
    try:
        if not save_dir.is_absolute():
            raise ValueError("the path is not absolute")
        created = fsops.make_dirs(save_dir)
        step = "error.save_dir_not_writable"
        _probe_writable(save_dir)
        step = "error.cannot_write_settings"
        if previous is None or Path(previous.save_dir) != save_dir:
            project = new.project_path()
            if project is None or not project.is_dir():
                new = replace(new, current_project=None)  # FR-075
        write(new, settings_dir)
    except (OSError, ValueError) as error:
        fsops.remove_created(created, keep=settings_dir)
        target = Path(settings_dir) / FILE_NAME if step == "error.cannot_write_settings" else save_dir
        raise SaveError(step, error, target) from error
    return new
