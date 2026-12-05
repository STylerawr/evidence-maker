"""Tray icon and popup menu on a dedicated thread with its own message loop (FR-001, FR-002)."""

import queue
import threading

import win32api
import win32con
import win32gui

from ..base import MenuItem

_WM_TRAY = win32con.WM_APP + 1
_WM_CALL = win32con.WM_APP + 2
_ICON_ID = 1
_FIRST_COMMAND = 100
_NIIF_WARNING = 0x02
_NIIF_NOSOUND = 0x10


class WinTray:
    def __init__(self):
        self._calls: queue.Queue = queue.Queue()
        self._ready = threading.Event()
        self._hwnd = None
        self._icon = None
        self._state = None
        self._strings = {}
        self._on_select = None
        self._thread = threading.Thread(target=self._run, name="tray", daemon=True)

    def start(self, on_select) -> None:
        self._on_select = on_select
        self._thread.start()
        if not self._ready.wait(5):
            raise RuntimeError("the tray icon could not be created")  # never stay resident without a menu

    def update(self, state, strings) -> None:
        strings = dict(strings)
        self._marshal(lambda: self._apply(state, strings))

    def balloon(self, title: str, message: str) -> None:
        def show():
            win32gui.Shell_NotifyIcon(win32gui.NIM_MODIFY, (
                self._hwnd, _ICON_ID, win32gui.NIF_INFO, _WM_TRAY, self._icon, "", message[:255], 10000,
                title[:63], _NIIF_WARNING | _NIIF_NOSOUND))

        self._marshal(show)

    def stop(self) -> None:
        if self._thread.is_alive() and self._hwnd:
            self._marshal(lambda: win32gui.DestroyWindow(self._hwnd))
            self._thread.join(2)

    # ----- tray thread -----
    def _marshal(self, function) -> None:
        self._calls.put(function)
        if self._hwnd:
            win32gui.PostMessage(self._hwnd, _WM_CALL, 0, 0)

    def _run(self) -> None:
        taskbar_created = win32gui.RegisterWindowMessage("TaskbarCreated")
        window_class = win32gui.WNDCLASS()
        window_class.hInstance = win32api.GetModuleHandle(None)
        window_class.lpszClassName = "EvidenceMakerTray"
        window_class.lpfnWndProc = {
            _WM_TRAY: self._on_tray,
            _WM_CALL: self._on_call,
            taskbar_created: self._on_taskbar_created,
            win32con.WM_DESTROY: self._on_destroy,
        }
        atom = win32gui.RegisterClass(window_class)
        self._icon = win32gui.LoadIcon(0, win32con.IDI_APPLICATION)
        self._hwnd = win32gui.CreateWindow(atom, "EvidenceMaker", 0, 0, 0, 0, 0, 0, 0,
                                           window_class.hInstance, None)
        self._add_icon()
        self._on_call(None, None, None, None)
        self._ready.set()
        win32gui.PumpMessages()

    def _tooltip(self) -> str:
        lines = self._state.status_lines if self._state else ()
        return "\n".join(("EvidenceMaker", *lines))[:127]

    def _notify_data(self):
        flags = win32gui.NIF_ICON | win32gui.NIF_MESSAGE | win32gui.NIF_TIP
        return (self._hwnd, _ICON_ID, flags, _WM_TRAY, self._icon, self._tooltip())

    def _add_icon(self) -> None:
        try:
            win32gui.Shell_NotifyIcon(win32gui.NIM_ADD, self._notify_data())
        except win32gui.error:
            pass  # the taskbar is not ready; TaskbarCreated adds it later

    def _apply(self, state, strings) -> None:
        self._state, self._strings = state, strings
        win32gui.Shell_NotifyIcon(win32gui.NIM_MODIFY, self._notify_data())

    def _on_taskbar_created(self, hwnd, message, wparam, lparam):
        self._add_icon()
        return 0

    def _on_call(self, hwnd, message, wparam, lparam):
        while True:
            try:
                function = self._calls.get_nowait()
            except queue.Empty:
                return 0
            try:
                function()
            except Exception:
                pass  # tray and notification errors are swallowed

    def _on_tray(self, hwnd, message, wparam, lparam):
        if lparam in (win32con.WM_LBUTTONUP, win32con.WM_RBUTTONUP):
            self._show_menu()
        return 0

    def _show_menu(self) -> None:
        if self._state is None:
            return
        menu = win32gui.CreatePopupMenu()
        for line in self._state.status_lines:
            win32gui.AppendMenu(menu, win32con.MF_STRING | win32con.MF_GRAYED, 0, line.replace("&", "&&"))
        win32gui.AppendMenu(menu, win32con.MF_SEPARATOR, 0, "")
        items = list(MenuItem)
        for index, item in enumerate(items):
            flags = win32con.MF_STRING
            if not self._state.enabled[item.value]:
                flags |= win32con.MF_GRAYED
            win32gui.AppendMenu(menu, flags, _FIRST_COMMAND + index, self._strings[item.value])
        x, y = win32gui.GetCursorPos()
        try:
            win32gui.SetForegroundWindow(self._hwnd)
        except win32gui.error:
            pass
        command = win32gui.TrackPopupMenu(
            menu, win32con.TPM_RETURNCMD | win32con.TPM_NONOTIFY | win32con.TPM_RIGHTBUTTON,
            x, y, 0, self._hwnd, None)
        win32gui.PostMessage(self._hwnd, win32con.WM_NULL, 0, 0)
        win32gui.DestroyMenu(menu)
        if command >= _FIRST_COMMAND:
            self._on_select(items[command - _FIRST_COMMAND])

    def _on_destroy(self, hwnd, message, wparam, lparam):
        try:
            win32gui.Shell_NotifyIcon(win32gui.NIM_DELETE, (self._hwnd, _ICON_ID))
        except win32gui.error:
            pass
        win32gui.PostQuitMessage(0)
        return 0
