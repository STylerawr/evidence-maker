"""Rename dialog of the list screen (FR-009, FR-032a, FR-033, FR-064, FR-066)."""

from ..core import i18n
from .name_form import NameForm


class RenameDialog:
    """Belongs to the list window; the list's actions are unavailable while it is open (FR-008)."""

    def __init__(self, host, parent, path, on_closed):
        self.host, self.path, self._on_closed, self.parent = host, path, on_closed, parent
        self._busy = False
        self.closed = False
        self.window = host.new_window(host.t("screen.rename"))
        self.window.resizable(False, False)
        self.window.transient(parent)
        self.window.protocol("WM_DELETE_WINDOW", self.cancel)
        host.send("rename_dialog", open=True)
        self.form = NameForm(host, self.window, self.rename, self.cancel, unchanged=path.name)
        self.form.set_name(path.name)
        host.place(self.window, parent)
        host.bring_to_front(self.window)
        self.form.entry.focus_set()  # bring_to_front takes the focus for the window: give it to the name field

    def rename(self, new_name: str) -> None:
        if self._busy or self.closed:
            return
        self._busy = True
        self.host.request("rename", self._renamed, path=str(self.path), new_name=new_name)

    def _renamed(self, result) -> None:
        self._busy = False
        if self.closed:
            return
        if result["ok"]:
            self.cancel()
        elif result["errors"] == ["error.folder_not_found"]:
            self.cancel()  # FR-064: close, re-read, say so
            self.host.show_text(i18n.resolve(self.host.lang, result["errors"][0]), self.parent)
        else:
            self.form.show(result["errors"])

    def cancel(self) -> None:
        if self.closed:
            return
        self.closed = True
        self.window.destroy()
        self.host.send("rename_dialog", open=False)
        self._on_closed()
