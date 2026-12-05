"""Project and session list (docs/mockups/html/List.html; FR-060 - FR-068).

Everything shown is read from disk on open, Refresh and each change the app reports.
"""

import os
import tkinter as tk
from tkinter import ttk

from ..core import i18n, tree
from ..core.pdf_export import ExportJob
from .export_view import ExportView
from .rename_dialog import RenameDialog

_COLUMNS = ("date", "shots", "pdf")


class ListScreen:
    def __init__(self, host, message):
        self.host = host
        self.window = host.new_window(host.t("screen.list"))
        self.window.geometry(f"{host.px(760)}x{host.fit_height(host.px(520))}")
        self.window.protocol("WM_DELETE_WINDOW", self.close)
        self.nodes: dict = {}
        self.export: ExportView | None = None
        self.rename: RenameDialog | None = None
        self.busy = False  # an existence check is waiting for its answer
        outer = ttk.Frame(self.window, padding=8)
        outer.pack(fill="both", expand=True)
        top = ttk.Frame(outer)
        top.pack(fill="x")
        self.refresh_button = ttk.Button(top, command=self.reload)
        self.refresh_button.pack(side="right")
        self.location = ttk.Label(top)
        self.location.pack(side="left")
        self.missing = ttk.Label(outer, foreground="#a00000", wraplength=host.px(700), justify="left")
        self.bottom = ttk.Frame(outer)
        self.bottom.pack(side="bottom", fill="x")
        middle = ttk.Frame(outer)
        middle.pack(fill="both", expand=True, pady=6)
        self.middle = middle
        self.view = ttk.Treeview(middle, columns=_COLUMNS, selectmode="browse")
        for column, width, anchor in (("#0", 330, "w"), ("date", 150, "w"), ("shots", 70, "e"), ("pdf", 60, "center")):
            self.view.column(column, width=host.px(width), minwidth=host.px(40), anchor=anchor)
        scroll = ttk.Scrollbar(middle, orient="vertical", command=self.view.yview)
        self.view.configure(yscrollcommand=scroll.set)
        scroll.pack(side="right", fill="y")
        self.view.pack(side="left", fill="both", expand=True)
        self.view.bind("<<TreeviewSelect>>", lambda event: self._update_actions())
        for sequence in ("<Button-3>", "<Button-2>", "<Control-Button-1>"):
            if sequence == "<Button-3>" or self.window.tk.call("tk", "windowingsystem") == "aqua":
                self.view.bind(sequence, self._context_menu)
        self.buttons = ttk.Frame(self.bottom)
        self.buttons.pack(fill="x")
        self.action_buttons: dict = {}
        for key, command in self.actions():
            button = ttk.Button(self.buttons, command=command)
            button.pack(side="left", padx=(0, 6))
            self.action_buttons[key] = button
        self._language = None
        self._save_dir = None
        self._apply_texts()
        self.window.update_idletasks()
        # The action buttons must stay whole in every language: never narrower than they need.
        self.window.minsize(max(self.buttons.winfo_reqwidth() + host.px(16), host.px(480)), host.px(320))
        if self.window.winfo_reqwidth() > host.px(760):
            self.window.geometry(f"{self.window.winfo_reqwidth()}x{host.fit_height(host.px(520))}")
        self.reload()

    def actions(self):
        """``(string id, command)`` of the actions on the selected folder."""
        return (("list.capture_into", self.capture_into), ("list.export_pdf", self.export_pdf),
                ("list.rename", self.open_rename), ("list.open_folder", self.open_folder))

    def _apply_texts(self) -> None:
        t = self.host.t
        self._language = self.host.lang
        self.window.title(t("screen.list"))
        self.view.heading("#0", text=t("list.column_name"))
        for column in _COLUMNS:
            self.view.heading(column, text=t(f"list.column_{column}"))
        self.refresh_button.configure(text=t("list.refresh"))
        for key, button in self.action_buttons.items():
            button.configure(text=t(key))

    # ----- tree -----
    def reload(self) -> None:
        save_dir = self.host.state.get("save_dir")
        self._save_dir = save_dir
        selected = self.view.selection()
        opened = {iid for iid in self.nodes if self.view.exists(iid) and self.view.item(iid, "open")}
        position = self.view.yview()[0]
        self.view.delete(*self.view.get_children())
        self.nodes = {}
        result = tree.build(save_dir)
        self.location.configure(text=str(save_dir or ""))
        if result.missing_save_dir:
            self.missing.configure(text=self.host.t("list.missing_save_dir", path=save_dir))
            self.missing.pack(fill="x", before=self.middle)
        else:
            self.missing.pack_forget()
        self.mark(result)
        for project in result.projects:
            iid = self._insert("", project)
            self.view.item(iid, open=iid in opened or project.is_current or project.is_capturing)
            for session in project.children:
                self._insert(iid, session)
        kept = [iid for iid in selected if iid in self.nodes]
        if kept:
            self.view.selection_set(kept)
            self.view.focus(kept[0])
        self.view.yview_moveto(position)
        self._update_actions()

    def capturing_folder(self):
        capturing = self.host.state.get("capturing")
        return None if capturing is None else capturing["folder"]

    def mark(self, result) -> None:
        tree.mark(result, self.host.state.get("current_project"), self.capturing_folder())

    def label(self, node) -> str:
        marks = [self.host.t(key) for key, on in (("list.mark_current", node.is_current),
                                                  ("list.mark_capturing", node.is_capturing)) if on]
        return f"{node.name}  [{', '.join(marks)}]" if marks else node.name

    def _insert(self, parent, node) -> str:
        iid = str(node.path)
        self.nodes[iid] = node
        self.view.insert(parent, "end", iid=iid, text=self.label(node), values=(
            node.created.strftime("%Y-%m-%d %H:%M"), node.shots, tree.pdf_mark(node.pdf_count)))
        return iid

    def selected(self):
        selection = self.view.selection()
        return self.nodes.get(selection[0]) if selection else None

    # ----- actions -----
    def available(self) -> bool:
        """All list actions are unavailable while a rename dialog, an export or its summary is open."""
        return self.export is None and self.rename is None and not self.busy

    def _update_actions(self) -> None:
        enabled = self.available() and self.selected() is not None
        for button in self.action_buttons.values():
            button.configure(state="normal" if enabled else "disabled")
        idle = self.export is None and self.rename is None
        self.refresh_button.configure(state="normal" if idle else "disabled")

    def _context_menu(self, event) -> None:
        iid = self.view.identify_row(event.y)
        if not iid or not self.available():
            return
        self.view.selection_set(iid)
        self.view.focus(iid)
        menu = tk.Menu(self.window, tearoff=False)
        for key, command in self.actions():
            menu.add_command(label=self.host.t(key), command=command)
        menu.add_separator()
        menu.add_command(label=self.host.t("list.refresh"), command=self.reload)
        try:
            menu.tk_popup(event.x_root, event.y_root)
        finally:
            menu.grab_release()

    def invoke(self, request: str, node, then=None, **fields) -> None:
        """Ask the controller, which checks the folder's existence first (FR-064)."""
        if node is None or not self.available():
            return
        self.busy = True
        self._update_actions()

        def answered(result):
            if self.host.screens.get("list") is not self:
                return
            self.busy = False
            if result["ok"]:
                if then is not None:
                    then(result)
            else:
                self.refused(result["errors"])
            self._update_actions()

        self.host.request(request, answered, path=str(node.path), **fields)

    def refused(self, errors) -> None:
        self.reload()
        self.host.show_text("\n".join(i18n.resolve(self.host.lang, error) for error in errors), self.window)

    def capture_into(self) -> None:
        self.invoke("set_current_project", self.selected())

    def open_rename(self) -> None:
        node = self.selected()
        if node is None or not self.available():
            return
        reason = tree.check_action("rename", node.path, self.capturing_folder())
        if reason is not None:
            self.refused([reason])  # no effect, with the reason (FR-068)
            return
        self.rename = RenameDialog(self.host, self.window, node.path, self._rename_closed)
        self._update_actions()

    def _rename_closed(self) -> None:
        self.rename = None
        self.reload()

    def open_folder(self) -> None:
        self.invoke("open_folder", self.selected())

    def export_pdf(self) -> None:
        node = self.selected()
        self.invoke("check_export", node, lambda result: self._start_export(node, result.get("capturing")))

    def _start_export(self, node, capturing) -> None:
        make = ExportJob.for_project if node.kind == "project" else ExportJob.for_session
        try:
            job = make(node.path, capturing, self.host.state.get("images_per_page", 2), self.host.fileops)
        except OSError as error:
            self.host.send("log_error", operation="export_pdf", target=str(node.path),
                           cause=f"{type(error).__name__}: {error}")
            self.refused([{"key": "error.operation_failed",
                           "fields": {"operation": "write_file", "reason": error.strerror or str(error)}}])
            return
        self.buttons.pack_forget()
        self.export = ExportView(self.host, self.bottom, job, self._export_closed)
        self._update_actions()

    def _export_closed(self) -> None:
        self.export = None
        self.buttons.pack(fill="x")
        self.reload()

    # ----- messages and closing -----
    def on_state(self, message) -> None:
        if self.host.lang != self._language:
            self._apply_texts()
        self.reload()

    def on_fs_changed(self, message) -> None:
        self.reload()

    def close(self) -> None:
        if self.export is not None:
            return  # the list can be closed only after the export and its summary (FR-051)
        self.host.close_screen("list")

    def on_close(self) -> None:
        if self.rename is not None:
            self.rename.cancel()  # closing the list cancels the rename (FR-008)

    def on_quit(self) -> None:
        if self.export is not None:
            self.export.quit()
