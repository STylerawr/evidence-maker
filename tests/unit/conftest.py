from pathlib import Path

import pytest


@pytest.fixture
def png_factory():
    """Create a PNG file. ``scale`` is stored as pHYs DPI 96 * scale; None writes no pHYs."""

    def make(path: Path, size=(64, 48), scale=None, color=(10, 20, 30)) -> Path:
        from PIL import Image

        path.parent.mkdir(parents=True, exist_ok=True)
        options = {} if scale is None else {"dpi": (96 * scale, 96 * scale)}
        Image.new("RGB", size, color).save(path, "PNG", **options)
        return path

    return make


@pytest.fixture
def save_tree(tmp_path, png_factory):
    """Build ``save_dir`` from {project: {session: [file names]}}."""

    def build(layout: dict, size=(64, 48)) -> Path:
        root = tmp_path / "save_dir"
        root.mkdir(exist_ok=True)
        for project, sessions in layout.items():
            (root / project).mkdir(exist_ok=True)
            for session, files in sessions.items():
                folder = root / project / session
                folder.mkdir(exist_ok=True)
                for name in files:
                    if name.lower().endswith(".png"):
                        png_factory(folder / name, size=size)
                    else:
                        (folder / name).write_bytes(b"x")
        return root

    return build


@pytest.fixture
def settings_dir(tmp_path, monkeypatch) -> Path:
    """A temporary per-user settings folder to inject; profile variables also point under tmp_path."""
    folder = tmp_path / "settings"
    folder.mkdir()
    monkeypatch.setenv("APPDATA", str(tmp_path / "appdata"))
    monkeypatch.setenv("HOME", str(tmp_path / "home"))
    monkeypatch.setenv("USERPROFILE", str(tmp_path / "home"))
    return folder
