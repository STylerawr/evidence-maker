import subprocess

_SCRIPT = ("on run argv", "display notification (item 1 of argv) with title (item 2 of argv)", "end run")


class MacNotifier:
    """Notification Center through osascript: non-blocking, silent, errors swallowed (research R8)."""

    def notify_failure(self, title: str, message: str) -> None:
        command = ["osascript"]
        for line in _SCRIPT:
            command += ["-e", line]
        try:
            subprocess.Popen([*command, message, title], stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                             stderr=subprocess.DEVNULL)
        except OSError:
            pass
