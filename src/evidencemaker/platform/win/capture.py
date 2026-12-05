"""Active window capture with PrintWindow, cropped to the DWM extended frame (research R4, R6, R7).

Only the target window is drawn, so the cursor, overlapping windows and notifications never appear.
Runs on the capture worker; never shows UI or takes focus.
"""

import ctypes
import threading
from ctypes import wintypes

from ..base import CaptureResult

_GA_ROOT = 2
_DWMWA_EXTENDED_FRAME_BOUNDS = 9
_PW_RENDERFULLCONTENT = 0x00000002
_SHELL_CLASSES = {"Progman", "WorkerW", "Shell_TrayWnd", "Shell_SecondaryTrayWnd"}
_TIMEOUT = 0.9


class _BitmapInfoHeader(ctypes.Structure):
    _fields_ = [("biSize", wintypes.DWORD), ("biWidth", wintypes.LONG), ("biHeight", wintypes.LONG),
                ("biPlanes", wintypes.WORD), ("biBitCount", wintypes.WORD), ("biCompression", wintypes.DWORD),
                ("biSizeImage", wintypes.DWORD), ("biXPelsPerMeter", wintypes.LONG),
                ("biYPelsPerMeter", wintypes.LONG), ("biClrUsed", wintypes.DWORD),
                ("biClrImportant", wintypes.DWORD)]


class _BitmapInfo(ctypes.Structure):
    _fields_ = [("bmiHeader", _BitmapInfoHeader), ("bmiColors", wintypes.DWORD * 3)]


def _load():
    user32 = ctypes.WinDLL("user32", use_last_error=True)
    gdi32 = ctypes.WinDLL("gdi32", use_last_error=True)
    dwmapi = ctypes.WinDLL("dwmapi")
    for function, arguments, result in (
        (user32.IsWindow, [wintypes.HWND], wintypes.BOOL),
        (user32.IsWindowVisible, [wintypes.HWND], wintypes.BOOL),
        (user32.IsIconic, [wintypes.HWND], wintypes.BOOL),
        (user32.IsHungAppWindow, [wintypes.HWND], wintypes.BOOL),
        (user32.GetAncestor, [wintypes.HWND, wintypes.UINT], wintypes.HWND),
        (user32.GetClassNameW, [wintypes.HWND, wintypes.LPWSTR, ctypes.c_int], ctypes.c_int),
        (user32.GetWindowRect, [wintypes.HWND, ctypes.POINTER(wintypes.RECT)], wintypes.BOOL),
        (user32.GetDpiForWindow, [wintypes.HWND], wintypes.UINT),
        (user32.GetDC, [wintypes.HWND], wintypes.HDC),
        (user32.ReleaseDC, [wintypes.HWND, wintypes.HDC], ctypes.c_int),
        (user32.PrintWindow, [wintypes.HWND, wintypes.HDC, wintypes.UINT], wintypes.BOOL),
        (gdi32.CreateCompatibleDC, [wintypes.HDC], wintypes.HDC),
        (gdi32.CreateDIBSection, [wintypes.HDC, ctypes.POINTER(_BitmapInfo), wintypes.UINT,
                                  ctypes.POINTER(ctypes.c_void_p), wintypes.HANDLE, wintypes.DWORD],
         wintypes.HBITMAP),
        (gdi32.SelectObject, [wintypes.HDC, wintypes.HGDIOBJ], wintypes.HGDIOBJ),
        (gdi32.DeleteObject, [wintypes.HGDIOBJ], wintypes.BOOL),
        (gdi32.DeleteDC, [wintypes.HDC], wintypes.BOOL),
        (gdi32.GdiFlush, [], wintypes.BOOL),
        (dwmapi.DwmGetWindowAttribute, [wintypes.HWND, wintypes.DWORD, ctypes.c_void_p, wintypes.DWORD],
         ctypes.c_long),
    ):
        function.argtypes, function.restype = arguments, result
    return user32, gdi32, dwmapi


def _error(detail: str) -> CaptureResult:
    return CaptureResult(None, 1.0, None, detail)


class WinCapturer:
    def __init__(self):
        self._user32, self._gdi32, self._dwmapi = _load()

    def capture(self, press) -> CaptureResult:
        """Return within 1 s: a window that does not answer PrintWindow is abandoned as a failure."""
        results: list = []

        def run():
            try:
                results.append(self._capture(press))
            except Exception as error:
                results.append(_error(f"capture_failed: {type(error).__name__}: {error}"))

        thread = threading.Thread(target=run, name="printwindow", daemon=True)
        thread.start()
        thread.join(_TIMEOUT)
        return results[0] if results else _error("capture_failed: timeout")

    def _target(self, window):
        user32 = self._user32
        if not window or not user32.IsWindow(window):
            return None
        window = user32.GetAncestor(window, _GA_ROOT)
        if not window or not user32.IsWindowVisible(window) or user32.IsIconic(window):
            return None
        name = ctypes.create_unicode_buffer(256)
        user32.GetClassNameW(window, name, len(name))
        return None if name.value in _SHELL_CLASSES else window

    def _capture(self, press) -> CaptureResult:
        user32 = self._user32
        window = self._target(press.hwnd_or_none)
        if window is None:
            return _error("no_active_window")
        if user32.IsHungAppWindow(window):
            return _error("capture_failed: the window is not responding")
        full, frame = wintypes.RECT(), wintypes.RECT()
        if not user32.GetWindowRect(window, ctypes.byref(full)):
            return _error("capture_failed: GetWindowRect")
        if self._dwmapi.DwmGetWindowAttribute(window, _DWMWA_EXTENDED_FRAME_BOUNDS, ctypes.byref(frame),
                                              ctypes.sizeof(frame)) != 0:
            return _error("capture_failed: DwmGetWindowAttribute")
        width, height = full.right - full.left, full.bottom - full.top
        if width <= 0 or height <= 0 or frame.right <= frame.left or frame.bottom <= frame.top:
            return _error("capture_failed: empty window")
        scale = (user32.GetDpiForWindow(window) or 96) / 96
        image = self._render(window, width, height)
        if image is None:
            return _error("capture_failed: PrintWindow")
        image = image.crop((max(frame.left - full.left, 0), max(frame.top - full.top, 0),
                            min(frame.right - full.left, width), min(frame.bottom - full.top, height)))
        if image.getbbox() is None:
            return _error("capture_failed: blank image")
        x, y = int(press.cursor_xy[0]) - frame.left, int(press.cursor_xy[1]) - frame.top
        inside = 0 <= x < image.width and 0 <= y < image.height
        return CaptureResult(image, scale, (x, y) if inside else None, None)

    def _render(self, window, width, height):
        from PIL import Image

        user32, gdi32 = self._user32, self._gdi32
        info = _BitmapInfo()
        header = info.bmiHeader
        header.biSize = ctypes.sizeof(_BitmapInfoHeader)
        header.biWidth, header.biHeight = width, -height  # top-down
        header.biPlanes, header.biBitCount = 1, 32
        screen = user32.GetDC(None)
        memory = bitmap = previous = None
        try:
            memory = gdi32.CreateCompatibleDC(screen)
            bits = ctypes.c_void_p()
            bitmap = gdi32.CreateDIBSection(memory, ctypes.byref(info), 0, ctypes.byref(bits), None, 0)
            if not memory or not bitmap:
                return None
            previous = gdi32.SelectObject(memory, bitmap)
            if not user32.PrintWindow(window, memory, _PW_RENDERFULLCONTENT):
                return None
            gdi32.GdiFlush()
            data = ctypes.string_at(bits, width * height * 4)
            return Image.frombuffer("RGB", (width, height), data, "raw", "BGRX", 0, 1)
        finally:
            if previous:
                gdi32.SelectObject(memory, previous)
            if bitmap:
                gdi32.DeleteObject(bitmap)
            if memory:
                gdi32.DeleteDC(memory)
            user32.ReleaseDC(None, screen)
