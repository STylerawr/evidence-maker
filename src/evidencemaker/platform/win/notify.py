class WinNotifier:
    """Balloon on the tray icon: no sound, never takes focus, errors swallowed (research R8)."""

    def __init__(self, tray):
        self._tray = tray

    def notify_failure(self, title: str, message: str) -> None:
        self._tray.balloon(title, message)
