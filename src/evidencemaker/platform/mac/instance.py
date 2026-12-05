"""Single instance through ``flock`` on a file in the settings folder (research R15)."""

import fcntl
from pathlib import Path


class MacInstanceLock:
    def __init__(self, settings_dir: Path):
        self._path = Path(settings_dir) / "instance.lock"
        self._handle = None

    def acquire(self) -> bool:
        self._path.parent.mkdir(parents=True, exist_ok=True)
        self._handle = open(self._path, "a")  # held until the process exits
        try:
            fcntl.flock(self._handle, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError:
            self._handle.close()
            return False
        return True
