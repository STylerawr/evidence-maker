"""Folder name entry with live validation, shared by New Project and Rename (FR-009, FR-032, FR-033)."""

import tkinter as tk
from tkinter import ttk

from ..core import i18n, naming


class NameForm:
    """``submit(name)`` is called on OK; ``cancel()`` on Cancel. Rejections keep the dialog open."""

    def __init__(self, host, window, submit, cancel, unchanged: str | None = None):
        self.host, self.window, self._submit = host, window, submit
        self._unchanged = unchanged  # Rename: OK with the present name is always accepted (FR-009)
        frame = ttk.Frame(window, padding=16)
        frame.pack(fill="both", expand=True)
        ttk.Label(frame, text=host.t("field.folder_name")).pack(anchor="w")
        self.name = tk.StringVar(window)
        self.entry = ttk.Entry(frame, textvariable=self.name, width=48)
        self.entry.pack(fill="x", pady=(4, 4))
        # Wrap at the entry's width (48 characters of the display's font), not at a fixed pixel count.
        self.reasons = ttk.Label(frame, foreground="#b42318", wraplength=self.entry.winfo_reqwidth(), justify="left")
        self.reasons.pack(anchor="w", fill="x")
        buttons = ttk.Frame(frame)
        buttons.pack(anchor="e", pady=(8, 0))
        ttk.Button(buttons, text=host.t("button.cancel"), command=cancel).pack(side="left", padx=(0, 8))
        self.ok = ttk.Button(buttons, text=host.t("button.ok"), command=self.submit)
        self.ok.pack(side="left")
        self.name.trace_add("write", lambda *args: self.validate())
        window.bind("<Return>", lambda event: self.submit())
        window.bind("<Escape>", lambda event: cancel())
        self.validate()

    def set_name(self, name: str) -> None:
        self.name.set(name)
        self.entry.select_range(0, "end")
        self.entry.icursor("end")
        self.entry.focus_set()

    def validate(self) -> bool:
        name = self.name.get()
        reasons = [] if name == self._unchanged else naming.validate_name(name)
        self.show([f"reason.{reason}" for reason in reasons])
        self.ok.state(["disabled"] if reasons else ["!disabled"])
        return not reasons

    def show(self, errors) -> None:
        self.reasons.configure(text="\n".join(i18n.resolve(self.host.lang, error) for error in errors))

    def submit(self) -> None:
        if self.validate():
            self._submit(self.name.get())
