"""Settings and Initial setup (docs/mockups/html/Settings.html; FR-023, FR-070, FR-076). spec.md wins."""

import sys
import tkinter as tk
from tkinter import filedialog, ttk

from ..core import i18n

_SLOTS = ("capture", "red")
_STATE_KEYS = {"capture": "capture_key", "red": "red_circle_key"}
_LABELS = {"capture": "label.capture_key", "red": "label.red_key"}
_PERMISSIONS = ("screen_recording", "accessibility")
_ERROR_COLOR = "#b42318"
_OK_COLOR = "#067647"


class SettingsScreen:
    def __init__(self, host, message):
        self.host = host
        initial = message["screen"] == "initial_setup"
        state = host.state
        self.bindings = {slot: state.get(_STATE_KEYS[slot]) for slot in _SLOTS}
        self.waiting: str | None = None
        self._busy = False

        self.window = host.new_window(host.t("screen.initial_setup" if initial else "screen.settings"))
        self.window.resizable(False, False)
        self.window.protocol("WM_DELETE_WINDOW", self.cancel)
        frame = ttk.Frame(self.window, padding=20)
        frame.pack(fill="both", expand=True)
        if initial:
            self._note(frame, "settings.initial_note")

        self._heading(frame, "label.save_dir")
        row = ttk.Frame(frame)
        row.pack(fill="x")
        self.save_dir = tk.StringVar(self.window, state.get("save_dir", ""))
        ttk.Entry(row, textvariable=self.save_dir, width=52).pack(side="left", fill="x", expand=True)
        ttk.Button(row, text=host.t("button.browse"), command=self.browse).pack(side="left", padx=(8, 0))

        self.key_labels, self.reason_labels = {}, {}
        for slot in _SLOTS:
            self._heading(frame, _LABELS[slot])
            row = ttk.Frame(frame)
            row.pack(fill="x")
            self.key_labels[slot] = ttk.Label(row, width=40, relief="groove", padding=4)
            self.key_labels[slot].pack(side="left", fill="x", expand=True)
            ttk.Button(row, text=host.t("button.register"), takefocus=False,
                       command=lambda s=slot: self.register(s)).pack(side="left", padx=(8, 0))
            if slot == "red":
                ttk.Button(row, text=host.t("button.clear"), takefocus=False,
                           command=self.clear).pack(side="left", padx=(8, 0))
            self.reason_labels[slot] = ttk.Label(frame, foreground=_ERROR_COLOR)
            self.reason_labels[slot].pack(anchor="w")
            self._show_binding(slot)
        self._note(frame, "settings.key_note")

        self._heading(frame, "label.images_per_page")
        row = ttk.Frame(frame)
        row.pack(fill="x")
        self.images = tk.IntVar(self.window, state.get("images_per_page", 2))
        for count in (1, 2, 3):
            ttk.Radiobutton(row, text=host.t(f"settings.images_{count}"), value=count,
                            variable=self.images).pack(side="left", padx=(0, 16))

        self._heading(frame, "label.language")
        row = ttk.Frame(frame)
        row.pack(fill="x")
        self.language = tk.StringVar(self.window, state.get("language", "en"))
        for code, name in (("en", "English"), ("ja", "日本語")):
            ttk.Radiobutton(row, text=name, value=code, variable=self.language).pack(side="left", padx=(0, 16))

        self.permission_rows = {}
        if sys.platform == "darwin":
            self._build_permissions(frame)

        self.errors = ttk.Label(frame, foreground=_ERROR_COLOR, wraplength=self.host.px(520), justify="left")
        self.errors.pack(anchor="w", fill="x", pady=(8, 0))
        buttons = ttk.Frame(frame)
        buttons.pack(anchor="e", pady=(8, 0))
        ttk.Button(buttons, text=host.t("button.cancel"), command=self.cancel).pack(side="left", padx=(0, 8))
        ttk.Button(buttons, text=host.t("button.save"), command=self.save).pack(side="left")

    # ----- layout -----
    def _heading(self, parent, key) -> None:
        ttk.Label(parent, text=self.host.t(key)).pack(anchor="w", pady=(10, 4))

    def _note(self, parent, key) -> None:
        ttk.Label(parent, text=self.host.t(key), foreground="#515154", wraplength=self.host.px(520),
                  justify="left").pack(anchor="w", pady=(0, 4))

    def _build_permissions(self, frame) -> None:
        self._heading(frame, "settings.permissions")
        for name in _PERMISSIONS:
            row = ttk.Frame(frame)
            row.pack(fill="x", pady=2)
            ttk.Label(row, text=self.host.t(f"permission.{name}"), width=20).pack(side="left")
            status = ttk.Label(row, width=18)
            status.pack(side="left")
            button = ttk.Button(row, text=self.host.t("button.open_system_settings"),
                                command=lambda n=name: self.host.send("open_permission_settings", which=n))
            self.permission_rows[name] = (status, button)
        self.window.bind("<FocusIn>", lambda event: event.widget is self.window and self._ask_permissions())
        self._ask_permissions()

    def _ask_permissions(self) -> None:
        self.host.send("get_permissions")

    def on_permissions(self, message) -> None:
        for name, (status, button) in self.permission_rows.items():
            granted = bool(message.get(name))
            status.configure(text=self.host.t("permission.permitted" if granted else "permission.not_permitted"),
                             foreground=_OK_COLOR if granted else _ERROR_COLOR)
            if granted:
                button.pack_forget()
            else:
                button.pack(side="left")

    # ----- keys -----
    def _show_binding(self, slot) -> None:
        binding = self.bindings[slot]
        if slot == self.waiting:
            text = self.host.t("settings.waiting_key")
        elif binding is not None:
            text = binding["label"]
        else:
            text = self.host.t("label.unregistered" if slot == "red" else "label.not_registered")
        self.key_labels[slot].configure(text=text)

    def register(self, slot) -> None:
        # No cancel first: start_registration replaces a running registration, and a "canceled" answer for
        # the same slot would arrive late and end the new wait while the hook kept registering.
        previous_slot, self.waiting = self.waiting, None
        if previous_slot is not None:
            self._show_binding(previous_slot)
        self.waiting = slot
        self.errors.configure(text="")
        self.reason_labels[slot].configure(text="")
        self._show_binding(slot)
        other = "red" if slot == "capture" else "capture"
        self.host.request("start_registration", self._started, slot=slot,
                          previous=self.bindings[slot], other=self.bindings[other])

    def _started(self, result) -> None:
        if not result["ok"] and self._alive():
            slot, self.waiting = self.waiting, None
            if slot is not None:
                self._show_binding(slot)
            self._show_errors(result["errors"])

    def _stop_waiting(self) -> None:
        if self.waiting is not None:
            slot, self.waiting = self.waiting, None
            self.host.send("cancel_registration", slot=slot)
            self._show_binding(slot)

    def clear(self) -> None:
        self._stop_waiting()  # a running registration still compares against the key being cleared
        self.bindings["red"] = None
        self.reason_labels["red"].configure(text="")
        self._show_binding("red")

    def on_register_event(self, message) -> None:
        slot, outcome = message["slot"], message["outcome"]
        if slot != self.waiting:
            return  # an outcome of a registration this dialog already gave up
        if outcome == "rejected":
            self.reason_labels[slot].configure(text=self.host.t(f"reason.{message['reason']}"))
            return
        self.waiting = None
        if outcome == "accepted":
            self.bindings[slot] = message["binding"]
        self.reason_labels[slot].configure(text="")
        self._show_binding(slot)

    # ----- save / cancel -----
    def browse(self) -> None:
        self._stop_waiting()  # keys typed in the folder chooser must not be taken
        chosen = filedialog.askdirectory(parent=self.window, initialdir=self.save_dir.get() or None,
                                         mustexist=False)
        if chosen and self._alive():
            self.save_dir.set(chosen)

    def save(self) -> None:
        if self._busy:
            return
        self._stop_waiting()
        self._busy = True
        self.errors.configure(text="")
        self.host.request("save_settings", self._saved, settings={
            "save_dir": self.save_dir.get(), "capture_key": self.bindings["capture"],
            "red_circle_key": self.bindings["red"], "images_per_page": self.images.get(),
            "language": self.language.get()})

    def _alive(self) -> bool:
        return self.host.screens.get("settings") is self

    def _show_errors(self, errors) -> None:
        self.errors.configure(text="\n".join(i18n.resolve(self.host.lang, error) for error in errors))

    def _saved(self, result) -> None:
        self._busy = False
        if not self._alive():
            return
        if result["ok"]:
            self.host.close_screen("settings")
        else:
            self._show_errors(result["errors"])

    def cancel(self) -> None:
        self.host.close_screen("settings")

    def on_close(self) -> None:
        self._stop_waiting()
