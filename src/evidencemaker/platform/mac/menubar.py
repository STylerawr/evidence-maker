"""rumps menu bar. ``update`` may come from any thread; a main-thread timer applies it (FR-001, FR-002)."""

import threading

import rumps

from ..base import MenuItem

_TICK_SECONDS = 0.02


class MacTray:
    def __init__(self):
        self._lock = threading.Lock()
        self._pending = None
        self._app = None
        self._timer = None
        self._on_select = None
        self._tick = None

    def start(self, on_select) -> None:
        self._on_select = on_select
        self._app = rumps.App("EvidenceMaker", title="EM", quit_button=None)
        # Keys are fixed ids; the titles are replaced on every update.
        self._status = [rumps.MenuItem("status-0"), rumps.MenuItem("status-1")]
        self._items = {item: rumps.MenuItem(item.value) for item in MenuItem}
        self._app.menu = [*self._status, None, *self._items.values()]

    def update(self, state, strings) -> None:
        with self._lock:
            self._pending = (state, dict(strings))

    def run(self, tick) -> None:
        """Block on the main thread, calling ``tick`` (AppController.drain) from a rumps timer."""
        self._tick = tick
        self._timer = rumps.Timer(self._on_timer, _TICK_SECONDS)
        self._timer.start()
        self._app.run()

    def stop(self) -> None:
        pass

    def quit(self) -> None:
        rumps.quit_application()

    def _on_timer(self, timer) -> None:
        self._tick()
        with self._lock:
            pending, self._pending = self._pending, None
        if pending is not None:
            self._apply(*pending)

    def _apply(self, state, strings) -> None:
        for index, item in enumerate(self._status):
            visible = index < len(state.status_lines)
            item.title = state.status_lines[index] if visible else ""
            item._menuitem.setHidden_(not visible)
        for key, item in self._items.items():
            item.title = strings[key.value]
            # rumps grays an item that has no callback.
            item.set_callback(self._clicked(key) if state.enabled[key.value] else None)

    def _clicked(self, key):
        return lambda sender: self._on_select(key)
