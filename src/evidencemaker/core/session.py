"""One capture session and the worker that fills it (data-model.md "CaptureSession")."""

import queue
import threading
from datetime import datetime
from pathlib import Path
from types import SimpleNamespace

from . import fsops, imagemeta, naming, redcircle

_CLOSE = object()


class StartRefused(Exception):
    """A refusal with its own message (FR-038, FR-077); not an error, so not logged."""

    def __init__(self, key: str, **fields):
        super().__init__(key)
        self.key, self.fields = key, fields


class CaptureSession:
    def __init__(self, project: Path, folder: Path):
        self.project, self.folder = project, folder
        self.next_seq = 1
        self.shots = 0
        self.failed = 0
        self._closed = False
        self._lock = threading.Lock()  # a late capture must not write while Stop removes the folder
        self.on_saved = None  # test mode: ``on_saved(press, path)`` after each saved PNG, on the worker thread

    @classmethod
    def start(cls, project: Path | None, permissions: dict, now: datetime) -> "CaptureSession":
        """The single place of the start checks, in order; then the session folder is created.

        Raises ``StartRefused``, or ``OSError`` when the folder cannot be created.
        """
        if project is None or not Path(project).is_dir():
            raise StartRefused("error.project_not_found")
        missing = [name for name, granted in permissions.items() if not granted]
        if missing:
            raise StartRefused("error.permission_missing", permissions=missing)
        name = naming.session_folder_name(now, [])
        return cls(Path(project), fsops.make_unique_dir(project, name))

    def handle_result(self, press, result) -> str | None:
        """Save the capture of ``press``. Returns None on success, else the cause of the failure."""
        with self._lock:
            if self._closed:
                return None
            if result.error is not None:
                self.failed += 1
                return result.error
            try:
                path = self._save(press, result)
            except Exception as error:  # a missed capture must be counted whatever the reason
                self.failed += 1
                return f"{type(error).__name__}: {error}"
            self.shots += 1
            if self.on_saved is not None:
                try:
                    self.on_saved(press, path)
                except Exception:
                    pass  # the PNG is saved: a failing observer must not turn it into a failure
            return None

    def _save(self, press, result) -> Path:
        if press.kind == "red" and result.cursor_in_image is not None:
            redcircle.draw_red_circle(result.image, result.cursor_in_image, result.scale)
        data = imagemeta.encode_png(result.image, result.scale)
        sequence = self.next_seq
        while True:
            path = self.folder / imagemeta.file_name(sequence, press.time)
            try:
                fsops.create_file_exclusive(path, data)
                break
            except FileExistsError:
                sequence += 1
        self.next_seq = sequence + 1
        return path

    def stop(self) -> None:
        """Close the session; with zero shots remove its folder (``rmdir`` only, FR-035)."""
        with self._lock:
            self._closed = True
            if self.shots == 0:
                fsops.remove_empty_dir(self.folder)


class CaptureWorker:
    """One thread that takes presses in order. ``on_outcome(cause or None)`` runs on that thread."""

    def __init__(self, session: CaptureSession, capture, on_outcome):
        self.session = session
        self._capture, self._on_outcome = capture, on_outcome
        self._queue: queue.Queue = queue.Queue()
        self._thread = threading.Thread(target=self._run, name="capture", daemon=True)
        self._thread.start()

    def submit(self, press) -> None:
        """Safe from any thread; only enqueues."""
        self._queue.put(press)

    def close(self) -> None:
        """Complete the presses already queued, then end the thread.

        No time limit: a press cut off here would vanish uncounted. Each capture is bounded by the capturer.
        """
        self._queue.put(_CLOSE)
        self._thread.join()

    def _run(self) -> None:
        while (press := self._queue.get()) is not _CLOSE:
            try:
                result = self._capture(press)
            except Exception as error:
                result = SimpleNamespace(image=None, scale=1.0, cursor_in_image=None,
                                         error=f"capture_failed: {type(error).__name__}: {error}")
            outcome = self.session.handle_result(press, result)
            try:
                self._on_outcome(outcome)
            except Exception:
                pass  # reporting must not stop the captures that follow
