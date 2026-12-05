"""Active window capture with ScreenCaptureKit's SCScreenshotManager (research R5 - R7).

Runs on the capture worker. The window-only filter excludes the shadow, the cursor and notifications.
"""

import io
import math
import threading
import time

import Foundation
import objc
import Quartz
import ScreenCaptureKit

from ..base import CaptureResult

_TIMEOUT = 0.95


def _error(detail: str) -> CaptureResult:
    return CaptureResult(None, 1.0, None, detail)


def _frontmost_window(pid):
    """The frontmost normal window of ``pid`` (the list is ordered front to back)."""
    options = Quartz.kCGWindowListOptionOnScreenOnly | Quartz.kCGWindowListExcludeDesktopElements
    for info in Quartz.CGWindowListCopyWindowInfo(options, Quartz.kCGNullWindowID) or ():
        if (info.get(Quartz.kCGWindowOwnerPID) == pid and info.get(Quartz.kCGWindowLayer) == 0
                and info.get(Quartz.kCGWindowAlpha, 1) > 0):
            return info
    return None


def _await(start, deadline):
    """Call ``start(handler)`` and wait for ``handler(value, error)``."""
    done, answer = threading.Event(), []

    def handler(value, error):
        answer.append((value, error))
        done.set()

    start(handler)
    if not done.wait(max(deadline - time.monotonic(), 0)):
        raise TimeoutError("timeout")
    value, error = answer[0]
    if value is None:
        raise RuntimeError(str(error.localizedDescription()) if error is not None else "no result")
    return value


def _to_pillow(cg_image):
    from PIL import Image

    data = Foundation.NSMutableData.data()
    destination = Quartz.CGImageDestinationCreateWithData(data, "public.png", 1, None)
    Quartz.CGImageDestinationAddImage(destination, cg_image, None)
    if not Quartz.CGImageDestinationFinalize(destination):
        raise RuntimeError("the image could not be converted")
    with Image.open(io.BytesIO(bytes(data))) as image:
        return image.convert("RGBA")


class MacCapturer:
    def capture(self, press) -> CaptureResult:
        try:
            with objc.autorelease_pool():  # the worker thread has no pool of its own
                return self._capture(press)
        except Exception as error:
            return _error(f"capture_failed: {type(error).__name__}: {error}")

    def _capture(self, press) -> CaptureResult:
        deadline = time.monotonic() + _TIMEOUT
        info = _frontmost_window(press.hwnd_or_none)  # the frontmost PID at the moment of the press
        if info is None:
            return _error("no_active_window")
        content = _await(
            lambda handler: ScreenCaptureKit.SCShareableContent
            .getShareableContentExcludingDesktopWindows_onScreenWindowsOnly_completionHandler_(True, True, handler),
            deadline)
        number = info[Quartz.kCGWindowNumber]
        window = next((w for w in content.windows() if w.windowID() == number), None)
        if window is None:
            return _error("no_active_window")
        content_filter = ScreenCaptureKit.SCContentFilter.alloc().initWithDesktopIndependentWindow_(window)
        scale = float(content_filter.pointPixelScale())
        size = content_filter.contentRect().size
        configuration = ScreenCaptureKit.SCStreamConfiguration.alloc().init()
        configuration.setShowsCursor_(False)
        configuration.setIgnoreShadowsSingleWindow_(True)
        configuration.setWidth_(round(size.width * scale))
        configuration.setHeight_(round(size.height * scale))
        cg_image = _await(
            lambda handler: ScreenCaptureKit.SCScreenshotManager
            .captureImageWithFilter_configuration_completionHandler_(content_filter, configuration, handler),
            deadline)
        image = _to_pillow(cg_image)
        bounds = info[Quartz.kCGWindowBounds]
        x = math.floor((press.cursor_xy[0] - bounds["X"]) * scale)  # not int(): just outside must stay negative
        y = math.floor((press.cursor_xy[1] - bounds["Y"]) * scale)
        inside = 0 <= x < image.width and 0 <= y < image.height
        return CaptureResult(image, scale, (x, y) if inside else None, None)
