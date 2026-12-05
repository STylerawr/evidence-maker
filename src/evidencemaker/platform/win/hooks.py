"""Low-level keyboard and mouse hooks on a dedicated thread with its own message loop (research R1, R3).

The callbacks only decide and enqueue; capture never happens here.
"""

import ctypes
import threading
from ctypes import wintypes
from datetime import datetime

from ..base import Press
from ..hooklogic import HookLogic
from . import keynames

_WH_KEYBOARD_LL, _WH_MOUSE_LL = 13, 14
_WM_QUIT = 0x0012
_KEY_MESSAGES = {0x0100: True, 0x0104: True, 0x0101: False, 0x0105: False}  # (SYS)KEYDOWN / (SYS)KEYUP
_BUTTON_MESSAGES = {0x0201: (1, True), 0x0202: (1, False), 0x0204: (2, True), 0x0205: (2, False),
                    0x0207: (3, True), 0x0208: (3, False), 0x020B: (None, True), 0x020C: (None, False)}
_LLKHF_EXTENDED, _LLKHF_INJECTED = 0x01, 0x10
_LLMHF_INJECTED = 0x01
_LEFT_RIGHT = (1, 2)
_MODIFIERS = (0x5B, 0x5C, 0xA0, 0xA1, 0xA2, 0xA3, 0xA4, 0xA5)

_LRESULT = ctypes.c_ssize_t


class _KeyData(ctypes.Structure):
    _fields_ = [("vkCode", wintypes.DWORD), ("scanCode", wintypes.DWORD), ("flags", wintypes.DWORD),
                ("time", wintypes.DWORD), ("dwExtraInfo", ctypes.c_size_t)]


class _MouseData(ctypes.Structure):
    _fields_ = [("pt", wintypes.POINT), ("mouseData", wintypes.DWORD), ("flags", wintypes.DWORD),
                ("time", wintypes.DWORD), ("dwExtraInfo", ctypes.c_size_t)]


def _load_user32():
    user32 = ctypes.WinDLL("user32", use_last_error=True)
    procedure = ctypes.WINFUNCTYPE(_LRESULT, ctypes.c_int, wintypes.WPARAM, wintypes.LPARAM)
    user32.SetWindowsHookExW.argtypes = [ctypes.c_int, procedure, wintypes.HINSTANCE, wintypes.DWORD]
    user32.SetWindowsHookExW.restype = wintypes.HHOOK
    user32.CallNextHookEx.argtypes = [wintypes.HHOOK, ctypes.c_int, wintypes.WPARAM, wintypes.LPARAM]
    user32.CallNextHookEx.restype = _LRESULT
    user32.UnhookWindowsHookEx.argtypes = [wintypes.HHOOK]
    user32.GetForegroundWindow.restype = wintypes.HWND
    user32.GetWindowThreadProcessId.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.DWORD)]
    user32.GetAsyncKeyState.argtypes = [ctypes.c_int]
    user32.GetAsyncKeyState.restype = ctypes.c_short
    user32.GetCursorPos.argtypes = [ctypes.POINTER(wintypes.POINT)]
    user32.GetMessageW.argtypes = [ctypes.POINTER(wintypes.MSG), wintypes.HWND, wintypes.UINT, wintypes.UINT]
    user32.PeekMessageW.argtypes = [ctypes.POINTER(wintypes.MSG), wintypes.HWND, wintypes.UINT, wintypes.UINT,
                                    wintypes.UINT]
    user32.PostThreadMessageW.argtypes = [wintypes.DWORD, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM]
    return user32, procedure


class WinInputHook:
    def __init__(self, accept_injected: bool = False):
        self._logic = HookLogic("win")
        self._accept_injected = accept_injected  # test mode: let automated checks press the keys
        self._on_press = self._on_register = None
        self._thread = None
        self._thread_id = 0
        self._ready = threading.Event()
        self._error = None

    def start(self, on_press, on_register_event) -> None:
        self._on_press, self._on_register = on_press, on_register_event
        self._thread = threading.Thread(target=self._run, name="hooks", daemon=True)
        self._thread.start()
        if not self._ready.wait(5) or self._error is not None:
            raise RuntimeError(f"the input hooks could not be installed: {self._error}")

    def set_mode(self, mode, capture_key, red_key) -> None:
        self._logic.set_mode(mode, capture_key, red_key)

    def set_own_pids(self, pids) -> None:
        self._logic.set_own_pids(pids)

    def stop(self) -> None:
        self._logic.set_mode("off", None, None)
        if self._thread is not None and self._thread.is_alive():
            self._user32.PostThreadMessageW(self._thread_id, _WM_QUIT, 0, 0)
            self._thread.join(2)

    # ----- hook thread -----
    def _run(self) -> None:
        hooks = []
        try:
            self._user32, procedure = _load_user32()
            kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
            kernel32.GetModuleHandleW.restype = wintypes.HMODULE
            kernel32.GetModuleHandleW.argtypes = [wintypes.LPCWSTR]
            self._thread_id = kernel32.GetCurrentThreadId()
            message = wintypes.MSG()
            self._user32.PeekMessageW(ctypes.byref(message), None, 0, 0, 0)  # create the message queue
            module = kernel32.GetModuleHandleW(None)
            self._callbacks = (procedure(self._keyboard), procedure(self._mouse))  # keep references alive
            for kind, callback in zip((_WH_KEYBOARD_LL, _WH_MOUSE_LL), self._callbacks):
                hook = self._user32.SetWindowsHookExW(kind, callback, module, 0)
                if not hook:
                    raise ctypes.WinError(ctypes.get_last_error())
                hooks.append(hook)
        except Exception as error:
            self._error = error
        self._ready.set()
        if self._error is None:
            while self._user32.GetMessageW(ctypes.byref(message), None, 0, 0) > 0:
                pass
        for hook in hooks:
            self._user32.UnhookWindowsHookEx(hook)

    def _foreground(self):
        window = self._user32.GetForegroundWindow()
        pid = wintypes.DWORD()
        self._user32.GetWindowThreadProcessId(window, ctypes.byref(pid))
        return window, pid.value

    def _modifiers_held(self, code) -> bool:
        return any(vk != code and self._user32.GetAsyncKeyState(vk) & 0x8000 for vk in _MODIFIERS)

    def _decide(self, kind, code, is_down, label, cursor) -> bool:
        window = [None]

        def foreground_pid():
            window[0], pid = self._foreground()
            return pid

        suppress, press, raw = self._logic.handle(
            kind, code, is_down, foreground_pid,
            lambda: self._modifiers_held(code if kind == "key" else None), label)
        if press is not None:
            self._on_press(Press(press, window[0], cursor(), datetime.now()))
        if raw is not None:
            self._on_register(raw)
        return suppress

    def _keyboard(self, n_code, wparam, lparam):
        try:
            if n_code == 0 and wparam in _KEY_MESSAGES:
                data = ctypes.cast(lparam, ctypes.POINTER(_KeyData)).contents
                if self._accept_injected or not data.flags & _LLKHF_INJECTED:
                    vk, scan, extended = data.vkCode, data.scanCode, bool(data.flags & _LLKHF_EXTENDED)

                    def cursor():
                        point = wintypes.POINT()
                        self._user32.GetCursorPos(ctypes.byref(point))
                        return (point.x, point.y)

                    if self._decide("key", vk, _KEY_MESSAGES[wparam],
                                    lambda: keynames.key_label(vk, scan, extended), cursor):
                        return 1
        except Exception:
            pass  # an error must never block input
        return self._user32.CallNextHookEx(None, n_code, wparam, lparam)

    def _mouse(self, n_code, wparam, lparam):
        try:
            if n_code == 0 and wparam in _BUTTON_MESSAGES:
                data = ctypes.cast(lparam, ctypes.POINTER(_MouseData)).contents
                code, is_down = _BUTTON_MESSAGES[wparam]
                if code is None:  # XBUTTON1 = 1, XBUTTON2 = 2 in the high word; anything else is malformed
                    button = data.mouseData >> 16
                    code = 3 + button if button in (1, 2) else None
                # Mouse utilities resend the middle and side buttons as injected input, so only injected left and
                # right clicks are ignored (research R1).
                if code is not None and (self._accept_injected
                                         or not (data.flags & _LLMHF_INJECTED and code in _LEFT_RIGHT)):
                    point = (data.pt.x, data.pt.y)
                    if self._decide("mouse", code, is_down, lambda: keynames.mouse_label(code), lambda: point):
                        return 1
        except Exception:
            pass
        return self._user32.CallNextHookEx(None, n_code, wparam, lparam)
