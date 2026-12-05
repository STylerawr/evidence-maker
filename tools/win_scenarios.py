"""Automated Windows checks of the quickstart scenarios that need real hooks and captures.

Run from the repository root in a normal (not administrator) terminal, with EvidenceMaker not running:

    .venv\\Scripts\\python.exe tools\\win_scenarios.py

It runs the real input hooks, capturer, capture session and AppController in this process, with settings and the
save location in a new temporary folder, and presses the keys with SendInput (test mode: synthesized input is
accepted). The tray menu and the screens are not used: they are checked by hand or with the Cowork checklist.
Do not touch the keyboard or the mouse while it runs (about two minutes). The temporary folder is kept for
inspection and its path is printed at the end.
"""

import ctypes
import os
import re
import subprocess
import sys
import tempfile
import time
from ctypes import wintypes
from dataclasses import replace
from pathlib import Path

VK_F8, VK_F9, VK_X, VK_MENU = 0x77, 0x78, 0x58, 0x12  # red circle key, capture key, a typed letter, Alt
CAPTURE_KEY, RED_KEY = VK_F9, VK_F8
KEYEVENTF_KEYUP = 0x0002
INPUT_KEYBOARD = 1
DWMWA_EXTENDED_FRAME_BOUNDS = 9
LIMIT_MS = 1000  # SC-001


# ----- the target window, run as a child process -----
def run_target(log_path: str) -> None:
    """A plain window in another process: it is captured and logs every key it receives."""
    import tkinter as tk

    ctypes.windll.user32.SetProcessDpiAwarenessContext(ctypes.c_void_p(-4))
    root = tk.Tk()
    root.title("EvidenceMaker automated check - target")
    root.geometry("900x600+150+150")
    root.configure(bg="white")
    tk.Label(root, text="EvidenceMaker automated check\n\nDo not touch the keyboard or the mouse.",
             font=("Segoe UI", 18), bg="white", fg="black").pack(expand=True)
    log = open(log_path, "a", buffering=1, encoding="utf-8")
    root.bind("<KeyPress>", lambda event: log.write(f"down {event.keycode}\n"))
    root.update()
    frame = int(root.wm_frame(), 16)
    # A Japanese IME in kana mode would turn the typed letters into VK_PROCESSKEY: no IME for this window.
    ctypes.windll.imm32.ImmAssociateContextEx(wintypes.HWND(frame), None, 1)  # IACE_CHILDREN
    log.write(f"hwnd {frame}\n")
    root.lift()
    root.focus_force()
    root.mainloop()


# ----- Win32 helpers -----
class _KeyInput(ctypes.Structure):
    _fields_ = [("wVk", wintypes.WORD), ("wScan", wintypes.WORD), ("dwFlags", wintypes.DWORD),
                ("time", wintypes.DWORD), ("dwExtraInfo", ctypes.c_size_t)]


class _MouseInput(ctypes.Structure):
    _fields_ = [("dx", wintypes.LONG), ("dy", wintypes.LONG), ("mouseData", wintypes.DWORD),
                ("dwFlags", wintypes.DWORD), ("time", wintypes.DWORD), ("dwExtraInfo", ctypes.c_size_t)]


class _Union(ctypes.Union):
    _fields_ = [("ki", _KeyInput), ("mi", _MouseInput)]


class _Input(ctypes.Structure):
    _fields_ = [("type", wintypes.DWORD), ("u", _Union)]


def _user32():
    user32 = ctypes.WinDLL("user32", use_last_error=True)
    user32.SendInput.argtypes = [wintypes.UINT, ctypes.POINTER(_Input), ctypes.c_int]
    user32.SetForegroundWindow.argtypes = [wintypes.HWND]
    user32.GetForegroundWindow.restype = wintypes.HWND
    user32.GetWindowRect.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.RECT)]
    user32.GetDpiForWindow.argtypes = [wintypes.HWND]
    user32.FindWindowW.argtypes = [wintypes.LPCWSTR, wintypes.LPCWSTR]
    user32.FindWindowW.restype = wintypes.HWND
    user32.GetClassNameW.argtypes = [wintypes.HWND, wintypes.LPWSTR, ctypes.c_int]
    user32.MapVirtualKeyW.argtypes = [wintypes.UINT, wintypes.UINT]
    user32.SetCursorPos.argtypes = [ctypes.c_int, ctypes.c_int]
    return user32


class Input:
    def __init__(self):
        self.user32 = _user32()
        self.dwmapi = ctypes.WinDLL("dwmapi")

    def key(self, vk: int, down: bool) -> None:
        item = _Input(type=INPUT_KEYBOARD)
        item.u.ki = _KeyInput(vk, self.user32.MapVirtualKeyW(vk, 0), 0 if down else KEYEVENTF_KEYUP, 0, 0)
        if self.user32.SendInput(1, ctypes.byref(item), ctypes.sizeof(_Input)) != 1:
            raise ctypes.WinError(ctypes.get_last_error())

    def tap(self, vk: int) -> None:
        self.key(vk, True)
        self.key(vk, False)

    def foreground(self):
        return self.user32.GetForegroundWindow()

    def class_name(self, hwnd) -> str:
        buffer = ctypes.create_unicode_buffer(256)
        self.user32.GetClassNameW(hwnd, buffer, len(buffer))
        return buffer.value

    def focus(self, hwnd, accept=lambda window: False) -> bool:
        """``accept(window)`` also counts as success, for the desktop that Windows may report as WorkerW."""
        for _ in range(30):
            if self.foreground() == hwnd or accept(self.foreground()):
                return True
            self.tap(VK_MENU)  # an Alt press lets this process move the foreground
            self.user32.SetForegroundWindow(hwnd)
            time.sleep(0.1)
        return self.foreground() == hwnd or accept(self.foreground())

    def frame(self, hwnd) -> wintypes.RECT:
        rect = wintypes.RECT()
        if self.dwmapi.DwmGetWindowAttribute(wintypes.HWND(hwnd), DWMWA_EXTENDED_FRAME_BOUNDS, ctypes.byref(rect),
                                             ctypes.sizeof(rect)) != 0:
            self.user32.GetWindowRect(hwnd, ctypes.byref(rect))
        return rect


# ----- the app under test -----
class FakeTray:
    def __init__(self):
        self.state = None

    def start(self, on_select):
        pass

    def update(self, state, strings):
        self.state = state

    def stop(self):
        pass


class RecordingNotifier:
    def __init__(self):
        self.calls: list = []

    def notify_failure(self, title, message):
        self.calls.append((title, message))


class Harness:
    def __init__(self, root: Path):
        from evidencemaker.app import AppController
        from evidencemaker.core import settings as settings_store
        from evidencemaker.core.errorlog import ErrorLog
        from evidencemaker.core.keyspec import KeyBinding
        from evidencemaker.platform.base import PlatformBundle
        from evidencemaker.platform.win.capture import WinCapturer
        from evidencemaker.platform.win.fileops import WinFileOps
        from evidencemaker.platform.win.hooks import WinInputHook
        from evidencemaker.platform.win.instance import WinInstanceLock
        from evidencemaker.platform.win.paths import WinPaths
        from evidencemaker.platform.win.permissions import WinPermissions
        from evidencemaker.ui.transport import InProcessTransport

        self.root = root
        self.settings_dir, self.save_dir = root / "settings", root / "save"
        self.lock = WinInstanceLock()
        if not self.lock.acquire():
            sys.exit("EvidenceMaker is running: quit it from the tray menu, then run this again.")
        settings_dir, save_dir = self.settings_dir, self.save_dir

        class Paths(WinPaths):
            def settings_dir(self):
                return settings_dir

            def default_save_dir(self):
                return save_dir

            def open_in_file_manager(self, path):
                pass

        self.settings_dir.mkdir(parents=True)
        saved = settings_store.save(settings_store.Settings(
            save_dir=save_dir, capture_key=KeyBinding("win", "key", CAPTURE_KEY, "F9"),
            red_circle_key=KeyBinding("win", "key", RED_KEY, "F8")), None, settings_dir)
        for name in ("P1", "P2"):
            (save_dir / name).mkdir(parents=True, exist_ok=True)
        settings_store.write(replace(saved, current_project="P1"), settings_dir)

        self.notifier = RecordingNotifier()
        self.fileops = WinFileOps()
        platform = PlatformBundle("win", WinInputHook(accept_injected=True), WinCapturer(), FakeTray(),
                                  self.notifier, WinPermissions(), self.lock, Paths(), self.fileops)
        self.controller_end, self.ui_end = InProcessTransport.pair()
        self.messages: list = []
        self.ui_end.on_receive(self.messages.append)
        self.timing = settings_dir / "timing.log"
        self.controller = AppController(platform, self.controller_end, ErrorLog(settings_dir / "errors.log"),
                                        timing_log=self.timing)
        self.controller.start()
        platform.input.set_own_pids(frozenset({os.getpid()}))
        self.input = Input()
        self.target_log = root / "target.log"
        self.target = subprocess.Popen([sys.executable, __file__, "--target", str(self.target_log)])
        try:
            self.hwnd = self._wait_for_hwnd()
        except BaseException:
            self.target.kill()
            self.controller.shutdown()
            raise

    def _wait_for_hwnd(self) -> int:
        for _ in range(100):
            if self.target_log.exists():
                for line in self.target_log.read_text(encoding="utf-8").splitlines():
                    if line.startswith("hwnd "):
                        return int(line.split()[1])
            time.sleep(0.1)
        raise RuntimeError("the target window did not open")

    def wait(self, seconds: float) -> None:
        """Run the host thread's work (the Tk loop's job in the app) for ``seconds``."""
        end = time.perf_counter() + seconds
        while True:
            self.controller.drain()
            self.ui_end.poll()
            if time.perf_counter() >= end:
                return
            time.sleep(0.01)

    def key_downs(self, vk: int) -> int:
        return self.target_log.read_text(encoding="utf-8").splitlines().count(f"down {vk}")

    def timings(self, folder: Path) -> list[int]:
        if not self.timing.exists():
            return []
        rows = [line.split("\t") for line in self.timing.read_text(encoding="utf-8").splitlines()]
        return [int(row[2]) for row in rows if len(row) == 5 and row[3] == folder.name]

    def pngs(self, folder: Path) -> list[str]:
        return sorted(p.name for p in folder.glob("*.png")) if folder.is_dir() else []

    def start(self):
        failures = len(self.notifier.calls)
        self.controller.select("start_capture")
        self.wait(0.3)
        session = self.controller.state.session
        if session is None:
            raise RuntimeError(f"the capture did not start: {self.messages[-3:]}")
        return session, failures

    def stop(self) -> None:
        self.controller.select("stop_capture")
        self.wait(0.3)

    def close(self) -> None:
        try:
            self.controller.shutdown()
        finally:
            self.target.kill()


# ----- scenarios -----
class Report:
    def __init__(self):
        self.rows: list = []

    def add(self, scenario: str, ok, detail: str) -> None:
        verdict = {True: "PASS", False: "FAIL", None: "SKIP"}[ok]
        self.rows.append((scenario, verdict, detail))
        print(f"{verdict}  {scenario:<4} {detail}", flush=True)


def delays_text(delays: list[int]) -> str:
    if not delays:
        return "no timings"
    ordered = sorted(delays)
    p95 = ordered[min(len(ordered) - 1, int(len(ordered) * 0.95))]
    return f"delay ms: max {ordered[-1]}, 95 % {p95}, mean {sum(ordered) / len(ordered):.0f}"


def scenario_15(h: Harness, report: Report) -> None:
    environment = dict(os.environ, APPDATA=str(h.root / "second"))
    started = time.perf_counter()
    try:
        result = subprocess.run([sys.executable, "-m", "evidencemaker"], env=environment, timeout=20)
    except subprocess.TimeoutExpired:
        report.add("15", False, "a second instance kept running")
        return
    took = time.perf_counter() - started
    report.add("15", result.returncode == 0 and took < 10, f"second instance exited with {result.returncode} "
               f"after {took:.1f} s")


def scenario_6(h: Harness, report: Report) -> None:
    session, _ = h.start()
    existed = session.folder.is_dir()
    h.stop()
    report.add("6", existed and not session.folder.exists(), "zero-shot session folder created, then removed")


def scenario_5(h: Harness, report: Report) -> None:
    before = h.key_downs(CAPTURE_KEY)
    files = sorted(h.save_dir.rglob("*.png"))
    h.input.tap(CAPTURE_KEY)
    h.wait(0.5)
    delivered = h.key_downs(CAPTURE_KEY) - before
    report.add("5", delivered == 1 and sorted(h.save_dir.rglob("*.png")) == files,
               f"idle: key reached the window {delivered} time(s), no file saved")


def scenario_4(h: Harness, report: Report) -> None:
    before = h.key_downs(CAPTURE_KEY)
    session, failures = h.start()
    for _ in range(5):
        h.input.tap(CAPTURE_KEY)
        h.wait(1.2)
    h.input.key(CAPTURE_KEY, True)  # held for 3 s with auto-repeat: one capture
    end = time.perf_counter() + 3
    while time.perf_counter() < end:
        h.wait(0.033)
        h.input.key(CAPTURE_KEY, True)
    h.input.key(CAPTURE_KEY, False)
    h.wait(1.5)
    h.stop()
    names, delays = h.pngs(session.folder), h.timings(session.folder)
    leaked = h.key_downs(CAPTURE_KEY) - before
    ok = (len(names) == 6 and names[0].startswith("0001_") and len(delays) == 6 and max(delays) < LIMIT_MS
          and leaked == 0 and len(h.notifier.calls) == failures)
    report.add("4", ok, f"{len(names)} PNGs (6 expected), key reached the window {leaked} time(s); "
               f"{delays_text(delays)}")


def _red_pixels(path: Path) -> list[tuple[int, int]]:
    from PIL import Image

    with Image.open(path) as image:
        rgb = image.convert("RGB")
        width, height = rgb.size
        data = rgb.load()
        return [(x, y) for y in range(0, height, 2) for x in range(0, width, 2)
                if data[x, y][0] > 200 and data[x, y][1] < 80 and data[x, y][2] < 80]


def scenario_9(h: Harness, report: Report) -> None:
    frame = h.input.frame(h.hwnd)
    scale = (h.input.user32.GetDpiForWindow(h.hwnd) or 96) / 96
    inside = ((frame.left + frame.right) // 2, (frame.top + frame.bottom) // 2)
    outside = (frame.right + 40, frame.top + 40) if frame.right + 40 < h.input.user32.GetSystemMetrics(0) \
        else (frame.left - 40, frame.top + 40)
    session, _ = h.start()
    for point in (inside, outside):
        h.input.user32.SetCursorPos(*point)
        h.wait(0.3)
        h.input.tap(RED_KEY)
        h.wait(1.2)
    h.stop()
    names = h.pngs(session.folder)
    if len(names) != 2:
        report.add("9", False, f"{len(names)} PNGs (2 expected)")
        return
    red_in, red_out = _red_pixels(session.folder / names[0]), _red_pixels(session.folder / names[1])
    expected = (inside[0] - frame.left, inside[1] - frame.top)
    near = red_in and all(abs(x - expected[0]) <= 60 * scale and abs(y - expected[1]) <= 60 * scale
                          for x, y in red_in)
    report.add("9", bool(near) and not red_out,
               f"100 % only: red circle at the cursor inside the window ({len(red_in)} red samples), "
               f"none outside ({len(red_out)}); check 150 % and the look by hand")


def scenario_7(h: Harness, report: Report) -> None:
    desktop = h.input.user32.FindWindowW("Progman", None)
    session, failures = h.start()
    is_desktop = lambda window: h.input.class_name(window) in ("Progman", "WorkerW")  # noqa: E731
    focused = h.input.focus(desktop, is_desktop) if desktop else False
    errors = h.settings_dir / "errors.log"
    logged_before = errors.read_text(encoding="utf-8").count("capture") if errors.exists() else 0
    if not focused:
        h.stop()
        h.input.focus(h.hwnd)
        report.add("7", None, "the desktop could not be brought to the front; check by hand")
        return
    h.input.tap(CAPTURE_KEY)
    h.wait(1.2)
    failed = session.failed
    h.stop()
    h.input.focus(h.hwnd)
    logged = (errors.read_text(encoding="utf-8").count("capture") if errors.exists() else 0) > logged_before
    report.add("7", failed == 1 and len(h.notifier.calls) == failures + 1 and logged,
               f"desktop: failed count {failed}, notifications {len(h.notifier.calls) - failures}, logged {logged}")


def scenario_23(h: Harness, report: Report) -> None:
    h.controller.receive({"type": "set_current_project", "path": str(h.save_dir / "P2")})
    h.wait(0.2)
    session, _ = h.start()
    h.input.tap(CAPTURE_KEY)
    h.wait(1.2)
    h.stop()
    current = h.controller.state.settings.current_project
    ok = current == "P2" and session.folder.parent == h.save_dir / "P2" and len(h.pngs(session.folder)) == 1
    h.controller.receive({"type": "set_current_project", "path": str(h.save_dir / "P1")})
    h.wait(0.2)
    report.add("23", ok, f"current project {current}, session folder in {session.folder.parent.name}")


def scenario_18(h: Harness, report: Report):
    before_capture, before_typed = h.key_downs(CAPTURE_KEY), h.key_downs(VK_X)
    session, failures = h.start()
    started = time.perf_counter()
    for index in range(100):
        h.wait(max(0.0, started + index / 3 - time.perf_counter()))
        h.input.tap(CAPTURE_KEY)
        h.wait(0.1)
        h.input.tap(VK_X)
    h.wait(3)
    h.stop()
    names, delays = h.pngs(session.folder), h.timings(session.folder)
    typed, leaked = h.key_downs(VK_X) - before_typed, h.key_downs(CAPTURE_KEY) - before_capture
    ok = (len(names) == 100 and len(delays) == 100 and max(delays) < LIMIT_MS and typed == 100 and leaked == 0
          and len(h.notifier.calls) == failures)
    report.add("18", ok, f"{len(names)} PNGs (100 expected), typed letters received {typed}/100, key leaked "
               f"{leaked}; {delays_text(delays)}")
    return session.folder if len(names) == 100 else None


def _pdf_pages(path: Path) -> tuple[int, bool]:
    data = path.read_bytes()
    return len(re.findall(rb"/Type\s*/Page(?![a-zA-Z])", data)), b"/Outlines" in data


def scenario_10_11(h: Harness, report: Report, folder) -> None:
    from evidencemaker.core.pdf_export import ExportJob

    if folder is None:
        report.add("10", None, "needs the 100 PNGs of scenario 18")
        report.add("11", None, "needs the 100 PNGs of scenario 18")
        return
    started = time.perf_counter()
    job = ExportJob.for_session(folder, None, 2, h.fileops)
    job.run()
    took = time.perf_counter() - started
    if len(job.done) != 1:
        report.add("10", False, f"export failed: {job.failed} {job.causes}")
        report.add("11", None, "needs the PDF of scenario 10")
        return
    first = folder / job.done[0][1]
    pages, bookmarks = _pdf_pages(first)
    report.add("10", pages == 50 and bookmarks and took < 60,
               f"{pages} pages (50 expected), bookmarks {bookmarks}, {took:.1f} s (60 s limit); "
               "check the header date and the look by hand")
    (folder / sorted(folder.glob("0003_*.png"))[0].name).unlink()
    job = ExportJob.for_session(folder, None, 2, h.fileops)
    job.run()
    second = folder / job.done[0][1] if job.done else None
    ok = second is not None and second.name == f"{folder.name}_2.pdf" and first.exists()
    pages = _pdf_pages(second)[0] if second is not None else 0
    report.add("11", ok and pages == 50, f"new file {None if second is None else second.name}, old PDF kept "
               f"{first.exists()}, {pages} pages for 99 images; check the renumbered steps by hand")


def main() -> int:
    from evidencemaker.platform.win.dpi import enable_per_monitor_v2

    enable_per_monitor_v2()
    root = Path(tempfile.mkdtemp(prefix="evidencemaker-check-"))
    print("Do not touch the keyboard or the mouse until the results are printed (about two minutes).")
    for count in (3, 2, 1):
        print(f"  starting in {count}...", flush=True)
        time.sleep(1)
    harness = Harness(root)
    report = Report()

    def front() -> None:
        if not harness.input.focus(harness.hwnd):
            raise RuntimeError("the target window could not be brought to the front; nothing else may be in front")

    try:
        front()
        scenario_15(harness, report)
        front()
        scenario_6(harness, report)
        scenario_5(harness, report)
        scenario_4(harness, report)
        scenario_9(harness, report)
        scenario_7(harness, report)
        front()
        scenario_23(harness, report)
        front()
        folder = scenario_18(harness, report)
        scenario_10_11(harness, report, folder)
    except RuntimeError as error:
        print(f"Stopped: {error}")
        return 2
    finally:
        harness.close()
    failed = [row for row in report.rows if row[1] == "FAIL"]
    print(f"\n{len(report.rows) - len(failed)} of {len(report.rows)} without failure. Files: {root}")
    print(f"Save times of every PNG: {harness.timing}")
    return 1 if failed else 0


if __name__ == "__main__":
    if len(sys.argv) == 3 and sys.argv[1] == "--target":
        run_target(sys.argv[2])
    else:
        sys.exit(main())
