import os
from pathlib import Path


class WinFileOps:
    """``os.rename`` on Windows fails when the destination exists, so it never overwrites."""

    def rename_noreplace(self, src: Path, dst: Path) -> None:
        os.rename(src, dst)

    def publish_noreplace(self, tmp: Path, final: Path) -> None:
        os.rename(tmp, final)
