"""Screen Recording and Accessibility status. Preflight calls only, so nothing ever prompts (research R17)."""

import ctypes
import subprocess

import Quartz

_APPLICATION_SERVICES = "/System/Library/Frameworks/ApplicationServices.framework/ApplicationServices"
_PANES = {"screen_recording": "Privacy_ScreenCapture", "accessibility": "Privacy_Accessibility"}


class MacPermissions:
    def status(self):
        services = ctypes.CDLL(_APPLICATION_SERVICES)
        services.AXIsProcessTrusted.restype = ctypes.c_bool
        return {"screen_recording": bool(Quartz.CGPreflightScreenCaptureAccess()),
                "accessibility": bool(services.AXIsProcessTrusted())}

    def open_settings(self, which):
        url = f"x-apple.systempreferences:com.apple.preference.security?{_PANES[which]}"
        subprocess.Popen(["open", url], stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                         stderr=subprocess.DEVNULL)
