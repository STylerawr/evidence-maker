"""Display labels of keys and mouse buttons (never logged)."""

import ctypes

_MOUSE = {1: "Left button", 2: "Right button", 3: "Mouse middle button", 4: "Mouse side button 1",
          5: "Mouse side button 2"}


def mouse_label(code: int) -> str:
    return _MOUSE.get(code, f"Mouse button {code}")


def key_label(virtual_key: int, scan_code: int, extended: bool) -> str:
    buffer = ctypes.create_unicode_buffer(64)
    lparam = (scan_code << 16) | (int(extended) << 24)
    if ctypes.windll.user32.GetKeyNameTextW(lparam, buffer, len(buffer)):
        return buffer.value
    return f"Key 0x{virtual_key:02X}"
