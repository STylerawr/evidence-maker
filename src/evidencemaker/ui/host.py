"""Tk root, screen registry, message pump and message windows. In-process on Windows, a child on Mac."""

import tkinter as tk
import tkinter.font as tkfont
from tkinter import ttk

from ..core import i18n
from .screens import FACTORIES

_POLL_MS = 20
_EXIT_GRACE_MS = 300


class UIHost:
    def __init__(self, transport, fileops, exit_when_idle: bool = False, tick=None, root=None):
        self.transport = transport
        self.fileops = fileops  # used by PDF export only
        self.exit_when_idle = exit_when_idle
        self.tick = tick  # Windows: AppController.drain
        self.root = root or tk.Tk()
        self.root.withdraw()
        # Fonts follow the display scale, sizes given in pixels do not: scale those with ``px``.
        self.scale = max(1.0, self.root.winfo_fpixels("1i") / 96)
        linespace = tkfont.nametofont("TkDefaultFont").metrics("linespace")
        ttk.Style(self.root).configure("Treeview", rowheight=linespace + self.px(6))
        self.state: dict = {"language": "en"}
        self.screens: dict = {}
        self.messages: set = set()
        self.factories: dict = dict(FACTORIES)  # screen name -> factory(host, message)
        self._pending: dict = {}
        self._next_id = 0
        self._exit_job = None
        self._done = False
        transport.on_receive(self.receive)

    @property
    def lang(self) -> str:
        return self.state.get("language", "en")

    def t(self, key: str, **fields) -> str:
        return i18n.t(self.lang, key, **fields)

    def run(self) -> None:
        self._pump()
        self.root.mainloop()

    def stop(self) -> None:
        self._done = True
        self.root.quit()

    def _pump(self) -> None:
        if self._done:
            return
        try:
            self.transport.poll()
            if self.tick is not None:
                self.tick()
            if self.exit_when_idle and self.transport.closed:
                self.quit_all()
        finally:
            if not self._done:
                self.root.after(_POLL_MS, self._pump)

    # ----- outgoing -----
    def send(self, type_: str, **fields) -> None:
        self.transport.send({"type": type_, **fields})

    def request(self, type_: str, on_result=None, **fields) -> None:
        self._next_id += 1
        if on_result is not None:
            self._pending[self._next_id] = on_result
        self.send(type_, id=self._next_id, **fields)

    # ----- incoming -----
    def receive(self, message: dict) -> None:
        kind = message.get("type")
        if kind == "result":
            callback = self._pending.pop(message["id"], None)
            if callback is not None:
                callback(message)
        elif kind == "state":
            self.state = message
            self._forward("on_state", message)
        elif kind in ("fs_changed", "register_event", "permissions"):
            self._forward(f"on_{kind}", message)
        elif kind == "open_screen":
            self.open_screen(message)
        elif kind == "close_screen":
            self.close_screen(message["screen"])
        elif kind == "show_message":
            self.show_message(message["key"], message.get("fields") or {})
        elif kind == "quit":
            self.quit_all()

    def _forward(self, method: str, message: dict) -> None:
        for screen in list(self.screens.values()):
            handler = getattr(screen, method, None)
            if handler is not None:
                handler(message)

    # ----- screens -----
    @staticmethod
    def _slot(name: str) -> str:
        return "settings" if name == "initial_setup" else name

    def open_screen(self, message: dict) -> None:
        name = message["screen"]
        slot = self._slot(name)
        screen = self.screens.get(slot)
        if screen is None:
            factory = self.factories.get(slot)
            if factory is None:
                self.send("screen_closed", screen=name)
                self.show_message("error.not_implemented", {})
                return
            self._cancel_exit()
            screen = self.screens[slot] = factory(self, message)
            self.send("screen_opened", screen=name)
        self.bring_to_front(screen.window)

    def close_screen(self, name: str) -> None:
        slot = self._slot(name)
        screen = self.screens.pop(slot, None)
        if screen is None:
            return
        closing = getattr(screen, "on_close", None)
        if closing is not None:
            closing()
        screen.window.destroy()
        self.send("screen_closed", screen=slot)
        self._schedule_exit()

    def new_window(self, title: str) -> tk.Toplevel:
        window = tk.Toplevel(self.root)
        window.title(title)
        return window

    def px(self, size: float) -> int:
        """``size`` pixels at 100 % in this display's pixels."""
        return round(size * self.scale)

    def fit_height(self, height: int) -> int:
        """``height`` limited to the screen, so that the buttons at the bottom stay above the taskbar."""
        return min(height, int(self.root.winfo_screenheight() * 0.85))

    def _focused_window(self):
        try:
            focus = self.root.focus_get()
        except (KeyError, tk.TclError):  # Tk cannot name some focused widgets, such as an open menu
            return None
        return None if focus is None else focus.winfo_toplevel()

    def place(self, window, parent=None) -> None:
        """Put a new window over ``parent`` (by default the window with the focus), else in the screen's middle."""
        window.withdraw()  # placed before it is first shown; ``bring_to_front`` shows it
        window.update_idletasks()
        parent = parent or self._focused_window()
        width, height = window.winfo_reqwidth(), window.winfo_reqheight()
        if parent is not None and parent is not window and parent.winfo_ismapped():
            x = parent.winfo_rootx() + (parent.winfo_width() - width) // 2
            y = parent.winfo_rooty() + (parent.winfo_height() - height) // 3
        else:
            x = max(0, (window.winfo_screenwidth() - width) // 2)
            y = max(0, (window.winfo_screenheight() - height) // 3)
        window.geometry(f"+{x}+{y}")

    def bring_to_front(self, window) -> None:
        window.deiconify()
        window.lift()
        window.attributes("-topmost", True)
        window.after(200, lambda: window.winfo_exists() and window.attributes("-topmost", False))
        window.focus_force()

    # ----- message windows (not screens) -----
    def show_message(self, key: str, fields: dict) -> None:
        self.show_text(i18n.resolve(self.lang, {"key": key, "fields": fields}))

    def show_text(self, text: str, parent=None):
        """A message over ``parent``, by default over the window with the focus."""
        self._cancel_exit()
        parent = parent or self._focused_window()
        window = self.new_window(self.t("app.name"))
        window.resizable(False, False)
        content = ttk.Frame(window, padding=16)
        content.pack(fill="both", expand=True)
        # A short message would make the window too narrow for its title: keep a minimum width.
        content.columnconfigure(0, minsize=self.px(280))
        ttk.Label(content, text=text, wraplength=self.px(420), justify="left").grid(row=0, column=0, sticky="w")
        self.messages.add(window)

        def close():
            self.messages.discard(window)
            window.destroy()
            self._schedule_exit()

        ttk.Button(content, text=self.t("button.ok"), command=close).grid(row=1, column=0, sticky="e", pady=(12, 0))
        window.protocol("WM_DELETE_WINDOW", close)
        window.bind("<Return>", lambda event: close())
        self.place(window, parent)
        self.bring_to_front(window)
        return window

    # ----- exit -----
    def quit_all(self) -> None:
        for screen in list(self.screens.values()):
            quitting = getattr(screen, "on_quit", None)
            if quitting is not None:
                quitting()
        self.screens.clear()
        self.messages.clear()
        self.stop()

    def _cancel_exit(self) -> None:
        if self._exit_job is not None:
            self.root.after_cancel(self._exit_job)
            self._exit_job = None

    def _schedule_exit(self) -> None:
        if not self.exit_when_idle:
            return
        self._cancel_exit()
        self._exit_job = self.root.after(_EXIT_GRACE_MS, self._exit_if_idle)

    def _exit_if_idle(self) -> None:
        self._exit_job = None
        self.transport.poll()  # a screen requested during the grace period keeps the process alive
        if not self.screens and not self.messages:
            self.stop()
