"""Rotating error log (research R12). Never raises; never records key codes, labels or window titles."""

import logging
import re
from datetime import datetime
from logging.handlers import RotatingFileHandler
from pathlib import Path

logging.raiseExceptions = False


class _Handler(RotatingFileHandler):
    def _open(self):
        Path(self.baseFilename).parent.mkdir(parents=True, exist_ok=True)
        return super()._open()


def _one_line(value) -> str:
    """Tabs and line breaks separate fields and entries; other characters, such as in paths, are kept."""
    return re.sub(r"[\t\r\n]+", " ", str(value))


class ErrorLog:
    def __init__(self, path, max_bytes: int = 1_000_000):
        self.path = Path(path)
        self._handler = _Handler(self.path, maxBytes=max_bytes, backupCount=1, encoding="utf-8", delay=True)
        self._logger = logging.Logger("evidencemaker.errors")
        self._logger.addHandler(self._handler)

    def log_error(self, operation: str, target, cause) -> None:
        try:
            if isinstance(cause, BaseException):
                cause = f"{type(cause).__name__}: {cause}"
            stamp = datetime.now().astimezone().isoformat(timespec="seconds")
            self._logger.error("\t".join((stamp, _one_line(operation), _one_line(target), _one_line(cause))))
        except Exception:
            pass

    def close(self) -> None:
        self._handler.close()
