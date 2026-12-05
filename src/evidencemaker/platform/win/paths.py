import os
from pathlib import Path

from win32com.shell import shell, shellcon


class WinPaths:
    def settings_dir(self) -> Path:
        return Path(os.environ["APPDATA"]) / "EvidenceMaker"

    def default_save_dir(self) -> Path:
        documents = shell.SHGetFolderPath(0, shellcon.CSIDL_PERSONAL, None, 0)  # follows folder redirection
        return Path(documents) / "EvidenceMaker"

    def open_in_file_manager(self, path: Path) -> None:
        os.startfile(str(path))
