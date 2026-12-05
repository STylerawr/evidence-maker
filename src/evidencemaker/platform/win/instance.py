"""Single instance per user through a named mutex (research R15)."""

import win32api
import win32con
import win32event
import win32security
import winerror


class WinInstanceLock:
    def __init__(self):
        self._handle = None

    def acquire(self) -> bool:
        token = win32security.OpenProcessToken(win32api.GetCurrentProcess(), win32con.TOKEN_QUERY)
        user = win32security.GetTokenInformation(token, win32security.TokenUser)[0]
        name = f"Local\\EvidenceMaker.{win32security.ConvertSidToStringSid(user)}"
        self._handle = win32event.CreateMutex(None, False, name)  # held until the process exits
        return win32api.GetLastError() != winerror.ERROR_ALREADY_EXISTS
