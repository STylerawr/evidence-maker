"""Stand-ins used until the real input hook and capturer exist."""

from .base import CaptureResult


class StubInputHook:
    def start(self, on_press, on_register_event):
        pass

    def set_mode(self, mode, capture_key, red_key):
        pass

    def set_own_pids(self, pids):
        pass

    def stop(self):
        pass


class StubCapturer:
    def capture(self, press):
        return CaptureResult(None, 1.0, None, "not_implemented")
