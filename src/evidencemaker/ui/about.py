"""About screen: name, version and the licences (FR-080 - FR-082)."""

import tkinter as tk
from tkinter import ttk

from ..core import licenses

_COLUMNS = ("version", "license", "copyright")


class AboutScreen:
    def __init__(self, host, message):
        self.host = host
        path = licenses.find()
        try:  # read before the window exists: a failure must not leave an empty one behind
            sections = [] if path is None else licenses.parse(path.read_text(encoding="utf-8"))
        except (OSError, UnicodeError):
            sections = []
        self.sections = sections
        self.window = host.new_window(host.t("screen.about"))
        self.window.geometry(f"{host.px(680)}x{host.fit_height(host.px(560))}")
        self.window.protocol("WM_DELETE_WINDOW", self.close)
        frame = ttk.Frame(self.window, padding=12)
        frame.pack(fill="both", expand=True)
        title = host.t("app.name")
        if sections:
            title += "  " + host.t("about.version", version=sections[0].version)
        ttk.Label(frame, text=title, font=("TkDefaultFont", 14, "bold")).pack(anchor="w")
        ttk.Label(frame, text=host.t("about.licenses")).pack(anchor="w", pady=(8, 4))
        ttk.Button(frame, text=host.t("button.close"), command=self.close).pack(side="bottom", anchor="e", pady=(8, 0))
        self.view = ttk.Treeview(frame, columns=_COLUMNS, selectmode="browse", height=8)
        for column, width in (("#0", 220), ("version", 100), ("license", 110), ("copyright", 220)):
            self.view.column(column, width=host.px(width))
        self.view.heading("#0", text=host.t("list.column_name"))
        for column in _COLUMNS:
            self.view.heading(column, text=host.t(f"about.column_{column}"))
        for index, section in enumerate(sections):
            self.view.insert("", "end", iid=str(index), text=section.name,
                             values=(section.version, section.license, section.copyright))
        self.view.pack(fill="x")
        pane = ttk.Frame(frame)
        pane.pack(fill="both", expand=True, pady=(8, 0))
        self.text = tk.Text(pane, wrap="word", height=12)
        scroll = ttk.Scrollbar(pane, orient="vertical", command=self.text.yview)
        self.text.configure(yscrollcommand=scroll.set)
        scroll.pack(side="right", fill="y")
        self.text.pack(side="left", fill="both", expand=True)
        self.view.bind("<<TreeviewSelect>>", lambda event: self.show_selected())
        if sections:
            self.view.selection_set("0")
            self.show_selected()
        else:
            self._set_text(host.t("about.missing"))

    def show_selected(self) -> None:
        selection = self.view.selection()
        if not selection:
            return
        section = self.sections[int(selection[0])]
        head = [f"{section.name} {section.version}", section.copyright, section.license, section.note]
        self._set_text("\n".join(filter(None, head)) + "\n\n" + section.text)

    def _set_text(self, text: str) -> None:
        self.text.configure(state="normal")
        self.text.delete("1.0", "end")
        self.text.insert("1.0", text)
        self.text.configure(state="disabled")

    def close(self) -> None:
        self.host.close_screen("about")
