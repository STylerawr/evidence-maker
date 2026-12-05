"""New Project dialog (docs/mockups/html/NewProject.html; FR-030 - FR-033)."""

from .name_form import NameForm


class NewProjectScreen:
    def __init__(self, host, message):
        self.host = host
        self.window = host.new_window(host.t("screen.new_project"))
        self.window.resizable(False, False)
        self.window.protocol("WM_DELETE_WINDOW", self.cancel)
        self.form = NameForm(host, self.window, self.create, self.cancel)
        self._busy = False
        host.request("suggest_project_name", self._suggested)

    def cancel(self) -> None:
        self.host.close_screen("new_project")

    def create(self, name: str) -> None:
        if self._busy:
            return
        self._busy = True
        self.host.request("create_project", self._created, name=name)

    def _alive(self) -> bool:
        return self.host.screens.get("new_project") is self

    def _suggested(self, result) -> None:
        if self._alive() and result.get("ok") and not self.form.name.get():
            self.form.set_name(result["name"])

    def _created(self, result) -> None:
        self._busy = False
        if not self._alive():
            return
        if result["ok"]:
            self.host.close_screen("new_project")
        else:
            self.form.show(result["errors"])
