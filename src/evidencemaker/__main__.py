"""Entry point: single instance, OS dispatch, start the resident app."""

import os
import sys

from .app import AppController
from .core.errorlog import ErrorLog
from .platform.base import PlatformBundle

TEST_MODE_VARIABLE = "EVIDENCEMAKER_TEST_MODE"


def test_mode() -> bool:
    """Automated checks only (README.md, section "テストモード"): synthesized input is accepted and save times are logged."""
    return os.environ.get(TEST_MODE_VARIABLE) == "1"


def timing_log(settings_dir):
    return settings_dir / "timing.log" if test_mode() else None


def run_windows() -> int:
    from .platform.win.dpi import enable_per_monitor_v2

    enable_per_monitor_v2()
    from .platform.win.fileops import WinFileOps
    from .platform.win.hooks import WinInputHook
    from .platform.win.instance import WinInstanceLock
    from .platform.win.notify import WinNotifier
    from .platform.win.paths import WinPaths
    from .platform.win.permissions import WinPermissions
    from .platform.win.tray import WinTray

    instance = WinInstanceLock()
    if not instance.acquire():
        return 0
    from .platform.win.capture import WinCapturer
    from .ui.host import UIHost
    from .ui.transport import InProcessTransport

    tray, paths = WinTray(), WinPaths()
    platform = PlatformBundle("win", WinInputHook(accept_injected=test_mode()), WinCapturer(), tray,
                              WinNotifier(tray), WinPermissions(), instance, paths, WinFileOps())
    controller_end, ui_end = InProcessTransport.pair()
    host = UIHost(ui_end, platform.fileops)
    controller = AppController(platform, controller_end, ErrorLog(paths.settings_dir() / "errors.log"),
                               timing_log=timing_log(paths.settings_dir()))

    def exit_app():
        ui_end.poll()  # deliver "quit" so that a running export removes its temporary file
        host.stop()

    controller.on_exit = exit_app
    host.tick = controller.drain
    platform.input.set_own_pids(frozenset({os.getpid()}))
    controller.start()
    host.run()
    return 0


def run_mac() -> int:
    from .platform.mac.capture import MacCapturer
    from .platform.mac.eventtap import MacInputHook
    from .platform.mac.fileops import MacFileOps
    from .platform.mac.instance import MacInstanceLock
    from .platform.mac.menubar import MacTray
    from .platform.mac.notify import MacNotifier
    from .platform.mac.paths import MacPaths
    from .platform.mac.permissions import MacPermissions
    from .platform.mac.uichild import UiChild

    paths = MacPaths()
    instance = MacInstanceLock(paths.settings_dir())
    if not instance.acquire():
        return 0
    tray = MacTray()
    errorlog = ErrorLog(paths.settings_dir() / "errors.log")
    hook = MacInputHook()
    platform = PlatformBundle("mac", hook, MacCapturer(), tray, MacNotifier(), MacPermissions(), instance,
                              paths, MacFileOps())
    controller = AppController(platform, None, errorlog, on_exit=tray.quit,
                               timing_log=timing_log(paths.settings_dir()))
    controller.ui = UiChild(hook, controller.state_message, controller.ui_lost, errorlog)
    hook.set_own_pids(frozenset({os.getpid()}))
    controller.start()
    tray.run(controller.drain)
    return 0


def main() -> int:
    if sys.platform == "win32":
        return run_windows()
    if sys.platform == "darwin":
        return run_mac()
    print("EvidenceMaker runs on Windows and macOS only.", file=sys.stderr)
    return 1


if __name__ == "__main__":
    sys.exit(main())
