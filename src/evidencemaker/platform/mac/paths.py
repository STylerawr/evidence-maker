import subprocess
from pathlib import Path


class MacPaths:
    def settings_dir(self) -> Path:
        return Path.home() / "Library" / "Application Support" / "EvidenceMaker"

    def default_save_dir(self) -> Path:
        return Path.home() / "Documents" / "EvidenceMaker"

    def open_in_file_manager(self, path: Path) -> None:
        subprocess.run(["open", str(path)], check=True)
