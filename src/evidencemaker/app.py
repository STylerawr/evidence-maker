"""AppController: owns the application state and handles the menu, the hooks and the UI messages.

Everything here runs on the host thread (Tk on Windows, rumps on Mac). Other threads only ``post``.
"""

import os
import queue
import subprocess
from dataclasses import replace
from datetime import date, datetime
from pathlib import Path

from .core import fsops, i18n, naming, tree
from .core import settings as settings_store
from .core.keyspec import KeyBinding, Registration
from .core.menu_state import ITEMS, AppState, menu_state
from .core.session import CaptureSession, CaptureWorker, StartRefused

_SCREENS = {"settings": "settings", "initial_setup": "settings", "new_project": "new_project", "list": "list"}


def refusal(*errors, **extra) -> dict:
    return {"ok": False, "errors": list(errors), **extra}


def _binding(data) -> KeyBinding | None:
    return None if data is None else KeyBinding.from_json(data)


def _binding_json(binding):
    return None if binding is None else binding.to_json()


class AppController:
    def __init__(self, platform, ui, errorlog, on_exit=lambda: None, timing_log: Path | None = None):
        self.platform = platform
        self.timing_log = timing_log  # test mode only: one line per saved PNG (README.md, section "テストモード")
        self.ui = ui  # send / on_receive / poll / shutdown
        self.errorlog = errorlog
        self.on_exit = on_exit
        self.state = AppState()
        self.quitting = False
        self.registration: Registration | None = None
        self.worker: CaptureWorker | None = None
        self._events: queue.Queue = queue.Queue()
        self._handlers = {
            "start_registration": self._on_start_registration,
            "cancel_registration": self._on_cancel_registration,
            "save_settings": self._on_save_settings,
            "get_permissions": self._on_get_permissions,
            "open_permission_settings": self._on_open_permission_settings,
            "suggest_project_name": self._on_suggest_project_name,
            "create_project": self._on_create_project,
            "screen_opened": self._on_screen_opened,
            "screen_closed": self._on_screen_closed,
            "rename_dialog": self._on_rename_dialog,
            "export_state": self._on_export_state,
            "log_error": self._on_log_error,
            "check_export": self._on_check_export,
            "open_folder": self._on_open_folder,
            "pdf_written": self._on_pdf_written,
            "set_current_project": self._on_set_current_project,
            "rename": self._on_rename,
        }

    # ----- lifecycle -----
    def start(self) -> None:
        self.ui.on_receive(self.receive)
        self.platform.input.start(self.handle_press, lambda raw: self.post(self.handle_register_event, raw))
        self.platform.tray.start(lambda item: self.post(self.select, item))
        self.state.settings = settings_store.load(
            self.platform.paths.settings_dir(), self.platform.os_name, self.errorlog)
        self.state.setup_complete = self.state.settings is not None
        self.changed()
        if not self.state.setup_complete:
            self.open_screen("initial_setup")  # at every launch until it is completed (FR-073)

    def post(self, function, *args) -> None:
        """Queue work for the host thread; safe from any thread."""
        self._events.put((function, args))

    def drain(self) -> None:
        if self.quitting:
            return
        self.ui.poll()
        while not self.quitting:
            try:
                function, args = self._events.get_nowait()
            except queue.Empty:
                return
            try:
                function(*args)
            except Exception as error:  # one failed event must not stop the resident app
                self.errorlog.log_error(getattr(function, "__name__", "event"), "", error)

    # ----- state -----
    def state_message(self) -> dict:
        settings, session = self.state.settings, self.state.session
        return {
            "type": "state",
            "capturing": None if session is None else {
                "project": str(session.project), "folder": str(session.folder)},
            "current_project": getattr(settings, "current_project", None),
            "setup_complete": self.state.setup_complete,
            "language": self.state.language,
            "images_per_page": getattr(settings, "images_per_page", 2),
            "save_dir": str(getattr(settings, "save_dir", None) or self.platform.paths.default_save_dir()),
            "capture_key": _binding_json(getattr(settings, "capture_key", None)),
            "red_circle_key": _binding_json(getattr(settings, "red_circle_key", None)),
        }

    def changed(self) -> None:
        """Broadcast the state to the UI and redraw the menu."""
        self.ui.send(self.state_message())
        language = self.state.language
        strings = {item: i18n.t(language, f"menu.{item}") for item in ITEMS}
        self.platform.tray.update(menu_state(self.state), strings)

    def fs_changed(self, *paths) -> None:
        self.ui.send({"type": "fs_changed", "paths": [str(p) for p in paths]})

    def show_message(self, key: str, **fields) -> None:
        self.ui.send({"type": "show_message", "key": key, "fields": fields})

    def report_failure(self, operation: str, target, error) -> dict:
        """Log an OS failure (FR-092) and return the FR-093 message for it."""
        self.errorlog.log_error(operation, target, error)
        reason = getattr(error, "strerror", None) or str(error)
        return {"key": "error.operation_failed", "fields": {"operation": operation, "reason": reason}}

    # ----- hooks -----
    def handle_press(self, press) -> None:
        """Called on the hook thread: only enqueue. The capture worker does not wait for the host thread."""
        worker = self.worker
        if worker is not None:
            worker.submit(press)

    # ----- capture -----
    def _capture_outcome(self, session, cause) -> None:
        """Called on the worker thread. Success only updates the count (FR-015)."""
        if cause is not None:
            language = self.state.language
            message = "notify.no_active_window" if cause == "no_active_window" else "notify.capture_failed"
            self.errorlog.log_error("capture", session.folder, cause)
            self.platform.notifier.notify_failure(
                i18n.t(language, "notify.capture_failed_title"), i18n.t(language, message))
        self.post(self._captured, session, cause is None)

    def _log_timing(self, press, path) -> None:
        """Called on the worker thread right after a PNG is written."""
        saved = datetime.now()
        delay = (saved - press.time).total_seconds() * 1000
        line = (f"{press.time.isoformat(timespec='milliseconds')}\t{saved.isoformat(timespec='milliseconds')}"
                f"\t{delay:.0f}\t{path.parent.name}\t{path.name}\n")
        with open(self.timing_log, "a", encoding="utf-8") as log:
            log.write(line)

    def _captured(self, session, saved) -> None:
        if self.state.session is session:
            self.changed()
            if saved:
                self.fs_changed(session.folder)

    def _stop_session(self) -> None:
        session, worker = self.state.session, self.worker
        self.platform.input.set_mode("off", None, None)
        worker.close()  # presses made during the session are completed first
        self.worker = None
        try:
            session.stop()
        except OSError as error:
            failure = self.report_failure("delete_folder", session.folder, error)
            self.show_message(failure["key"], **failure["fields"])
        self.state.session = None
        self.changed()
        self.fs_changed(session.folder)

    def handle_register_event(self, raw) -> None:
        registration = self.registration
        if registration is None:
            return
        outcome = registration.feed(raw)
        if outcome is None:
            return
        if outcome != "rejected":
            self._end_registration()
        message = {"type": "register_event", "slot": registration.slot, "outcome": outcome}
        if outcome == "accepted":
            message["binding"] = registration.binding.to_json()
        elif outcome == "rejected":
            message["reason"] = registration.reason
        self.ui.send(message)

    def _end_registration(self) -> None:
        if self.registration is not None:
            self.registration = None
            self.platform.input.set_mode("off", None, None)

    # ----- menu -----
    def select(self, item) -> None:
        name = getattr(item, "value", item)
        if not menu_state(self.state).enabled.get(name):
            return
        handler = getattr(self, f"menu_{name}", None)
        if handler is not None:
            handler()

    def open_screen(self, screen: str, **fields) -> None:
        """Open a screen, or bring it to the front if it is already open (FR-008)."""
        if screen == "about":
            self.state.about_open = True
        else:
            self.state.open_screen = _SCREENS[screen]
        self.changed()
        self.ui.send({"type": "open_screen", "screen": screen, **fields})

    def menu_new_project(self) -> None:
        self.open_screen("new_project")

    def menu_open_list(self) -> None:
        self.open_screen("list")

    def menu_settings(self) -> None:
        self.open_screen("settings" if self.state.setup_complete else "initial_setup")

    def menu_about(self) -> None:
        self.open_screen("about")

    def menu_start_capture(self) -> None:
        settings = self.state.settings
        if settings.capture_key is None:  # for example a settings file from the other OS
            self.show_message("error.no_capture_key")
            return
        project = settings.project_path()
        try:
            session = CaptureSession.start(project, self.platform.permissions.status(), datetime.now())
        except StartRefused as refused:
            self.show_message(refused.key, **refused.fields)  # no screen is opened, nothing is logged
            return
        except OSError as error:
            failure = self.report_failure("create_folder", project, error)
            self.show_message(failure["key"], **failure["fields"])
            return
        self._end_registration()
        if self.timing_log is not None:
            session.on_saved = self._log_timing
        self.state.session = session
        self.worker = CaptureWorker(session, self.platform.capturer.capture,
                                    lambda cause: self._capture_outcome(session, cause))
        self.platform.input.set_mode("capture", settings.capture_key, settings.red_circle_key)
        self.changed()
        self.fs_changed(session.folder)

    def menu_stop_capture(self) -> None:
        self._stop_session()

    def menu_quit(self) -> None:
        """Quit without confirmation (FR-005): stop a running session, then ``shutdown`` sends ``quit``, on which
        the UI cancels any export (FR-051) and, on Mac, is given up to 5 s to exit.
        """
        if self.state.session is not None:
            self._stop_session()
        self.shutdown()

    def shutdown(self) -> None:
        self.quitting = True
        self.ui.send({"type": "quit"})
        self.ui.shutdown()
        self.platform.input.stop()
        self.platform.tray.stop()
        self.errorlog.close()
        self.on_exit()

    def ui_lost(self) -> None:
        """The Mac UI child is gone: forget its screens and re-enable the menu."""
        self._end_registration()
        self.state.open_screen = "none"
        self.state.about_open = False
        self.state.rename_open = False
        self.state.export = "none"
        self.changed()

    # ----- UI messages -----
    def receive(self, message: dict) -> None:
        handler = self._handlers.get(message.get("type"))
        if handler is None:
            result = refusal("error.not_implemented")
        else:
            try:
                result = handler(message) or {}
            except Exception as error:
                self.errorlog.log_error(message.get("type"), "", error)
                result = refusal({"key": "error.operation_failed",
                                  "fields": {"operation": "write_file", "reason": str(error)}})
        if "id" in message:
            self.ui.send({"type": "result", "id": message["id"], "ok": True, "errors": [], **result})

    # ----- settings and key registration -----
    def _on_start_registration(self, message):
        if self.state.session is not None:
            return refusal("error.unavailable_capturing")
        if self.platform.os_name == "mac" and not self.platform.permissions.status()["accessibility"]:
            # Without the event tap nothing would ever answer the wait, not even Esc.
            return refusal({"key": "error.permission_missing", "fields": {"permissions": ["accessibility"]}})
        # The dialog sends its unsaved bindings: FR-022 compares against what it is about to save.
        self.registration = Registration(self.platform.os_name, message["slot"],
                                         _binding(message.get("previous")), _binding(message.get("other")))
        self.platform.input.set_mode("register", None, None)

    def _on_cancel_registration(self, message):
        registration = self.registration
        if registration is None or registration.slot != message["slot"]:
            return
        self._end_registration()
        self.ui.send({"type": "register_event", "slot": registration.slot, "outcome": "canceled"})

    def _on_save_settings(self, message):
        if self.state.session is not None:
            return refusal("error.unavailable_capturing")
        data, previous = message["settings"], self.state.settings
        new = settings_store.Settings(
            save_dir=Path(data["save_dir"]).expanduser(),
            capture_key=_binding(data.get("capture_key")),
            red_circle_key=_binding(data.get("red_circle_key")),
            images_per_page=data["images_per_page"],
            language=data["language"],
            current_project=None if previous is None else previous.current_project,
        )
        try:
            saved = settings_store.save(new, previous, self.platform.paths.settings_dir())
        except settings_store.SaveError as error:
            if error.cause is not None:
                self.errorlog.log_error("save_settings", error.target, error.cause)
            return refusal(error.message())
        self._end_registration()
        self.state.settings = saved
        self.state.setup_complete = True
        self.changed()
        self.fs_changed(saved.save_dir)

    def _on_get_permissions(self, message):
        if self.platform.os_name == "mac":
            self.state.permissions = self.platform.permissions.status()
            self.ui.send({"type": "permissions", **self.state.permissions})

    def _on_open_permission_settings(self, message):
        self.platform.permissions.open_settings(message["which"])

    # ----- projects -----
    def _project_names(self) -> list[str]:
        try:
            return os.listdir(self.state.settings.save_dir)
        except OSError:
            return []

    def _on_suggest_project_name(self, message):
        return {"name": naming.default_project_name(date.today(), self._project_names())}

    def _on_create_project(self, message):
        if self.state.session is not None or not self.state.setup_complete:
            return refusal("error.unavailable_capturing")
        name = message["name"]
        reasons = [f"reason.{reason}" for reason in naming.validate_name(name)]
        if naming.is_duplicate(name, self._project_names()):
            reasons.append("reason.duplicate")
        if reasons:
            return refusal(*reasons)
        settings = self.state.settings
        folder = Path(settings.save_dir) / name
        created: list = []
        try:
            created = fsops.make_dirs(settings.save_dir)  # re-create a removed save location (FR-030)
            fsops.make_dir(folder)
        except FileExistsError:
            fsops.remove_created(created)
            return refusal("reason.duplicate")
        except OSError as error:
            fsops.remove_created(created)
            return refusal(self.report_failure("create_folder", folder, error))
        updated = replace(settings, current_project=name)  # FR-039
        try:
            settings_store.write(updated, self.platform.paths.settings_dir())
        except OSError as error:
            fsops.remove_created([*created, folder])  # leave nothing half-applied (FR-093)
            return refusal(self.report_failure("write_file", self.platform.paths.settings_dir(), error))
        self.state.settings = updated
        self.changed()
        self.fs_changed(folder)

    # ----- list -----
    @staticmethod
    def _missing(path) -> dict | None:
        """The FR-064 existence check, made before every other check of a list action."""
        return None if os.path.isdir(path) else refusal("error.folder_not_found")

    def _refused_action(self, action, path) -> dict | None:
        session = self.state.session
        reason = tree.check_action(action, path, None if session is None else session.folder)
        return None if reason is None else refusal(reason)

    def _on_set_current_project(self, message):
        path = Path(message["path"])
        if refused := self._refused_action("capture_into", path):
            return refused
        settings = self.state.settings
        project = path if fsops.same_folder(path.parent, settings.save_dir) else path.parent
        if not fsops.same_folder(project.parent, settings.save_dir):
            return refusal("error.folder_not_found")  # not under the save location any more
        updated = replace(settings, current_project=project.name)
        try:
            settings_store.write(updated, self.platform.paths.settings_dir())
        except OSError as error:
            return refusal(self.report_failure("write_file", self.platform.paths.settings_dir(), error))
        self.state.settings = updated
        self.changed()

    def _on_rename(self, message):
        path, new_name = Path(message["path"]), message["new_name"]
        if refused := self._missing(path):
            return refused
        if new_name == path.name:
            return None  # closes the dialog without doing anything (FR-009)
        if refused := self._refused_action("rename", path):
            return refused
        reasons = [f"reason.{reason}" for reason in naming.validate_name(new_name)]
        try:
            if naming.is_duplicate(new_name, fsops.list_names(path.parent), exclude=path.name):
                reasons.append("reason.duplicate")
            if reasons:
                return refusal(*reasons)
            settings = self.state.settings
            current = tree.current_after_rename(settings.save_dir, settings.current_project, path, new_name)
            target = fsops.rename_folder(self.platform.fileops, path, new_name)
        except FileExistsError:
            return refusal("reason.duplicate")
        except OSError as error:
            return refusal(self.report_failure("rename_folder", path, error))
        if current != settings.current_project:
            updated = replace(settings, current_project=current)
            try:
                settings_store.write(updated, self.platform.paths.settings_dir())
            except OSError as error:
                self._undo_rename(target, path.name)  # leave nothing half-applied (FR-093)
                return refusal(self.report_failure("write_file", self.platform.paths.settings_dir(), error))
            self.state.settings = updated
        self.changed()
        self.fs_changed(path, target)

    def _undo_rename(self, target, name) -> None:
        try:
            fsops.rename_folder(self.platform.fileops, target, name)
        except OSError as error:
            self.errorlog.log_error("rename_folder", target, error)
            self.fs_changed(target)

    def _on_check_export(self, message):
        session = self.state.session
        return self._missing(message["path"]) or {
            "capturing": None if session is None else str(session.folder)}

    def _on_open_folder(self, message):
        path = Path(message["path"])
        if refused := self._missing(path):
            return refused
        try:
            self.platform.paths.open_in_file_manager(path)
        except (OSError, subprocess.SubprocessError) as error:  # Mac runs ``open``
            return refusal(self.report_failure("open_folder", path, error))

    def _on_pdf_written(self, message):
        self.fs_changed(message["path"])

    # ----- screens -----
    def _on_screen_opened(self, message):
        screen = message["screen"]
        if screen == "about":
            self.state.about_open = True
        else:
            self.state.open_screen = _SCREENS[screen]
        self.changed()

    def _on_screen_closed(self, message):
        screen = message["screen"]
        if screen == "about":
            self.state.about_open = False
        elif self.state.open_screen == _SCREENS[screen]:
            self.state.open_screen = "none"
            if _SCREENS[screen] == "settings":
                self._end_registration()
            if screen == "list":
                self.state.rename_open = False
                self.state.export = "none"
        self.changed()

    def _on_rename_dialog(self, message):
        self.state.rename_open = bool(message["open"]) and self.state.open_screen == "list"
        self.changed()

    def _on_export_state(self, message):
        self.state.export = message["state"] if self.state.open_screen == "list" else "none"
        self.changed()

    def _on_log_error(self, message):
        self.errorlog.log_error(message["operation"], message["target"], message["cause"])
