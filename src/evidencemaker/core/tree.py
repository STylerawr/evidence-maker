"""The project / session tree read from disk, from names only (data-model.md "TreeNode")."""

import os
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path

from . import fsops, imagemeta


@dataclass
class Node:
    kind: str  # "project" or "session"
    name: str
    path: Path
    created: datetime
    shots: int
    pdf_count: int | None = None  # sessions only
    is_current: bool = False
    is_capturing: bool = False
    children: list = field(default_factory=list)


@dataclass
class Tree:
    projects: list
    missing_save_dir: bool = False


def pdf_mark(count: int | None) -> str:
    if not count:
        return ""
    return "✓" if count == 1 else f"✓{count}"


def is_pdf(name: str) -> bool:
    return name.lower().endswith(".pdf")  # ``.~*.pdf.tmp`` never matches


def _folders(path) -> list[str]:
    with os.scandir(path) as entries:
        return sorted(e.name for e in entries if e.is_dir())


def _session(path: Path) -> Node:
    with os.scandir(path) as entries:
        files = [e.name for e in entries if e.is_file()]
    return Node("session", path.name, path, fsops.folder_created(path),
                sum(map(imagemeta.is_png, files)), sum(map(is_pdf, files)))


def _project(path: Path) -> Node:
    sessions = []
    for name in _folders(path):
        try:
            sessions.append(_session(path / name))
        except OSError:
            continue  # removed or unreadable while scanning
    return Node("project", path.name, path, fsops.folder_created(path),
                sum(s.shots for s in sessions), children=sessions)


def build(save_dir) -> Tree:
    if save_dir is None or not os.path.isdir(save_dir):
        return Tree([], missing_save_dir=True)
    root = Path(save_dir)
    try:
        names = _folders(root)
    except OSError:
        return Tree([], missing_save_dir=True)
    projects = []
    for name in names:
        try:
            projects.append(_project(root / name))
        except OSError:
            continue
    return Tree(projects)


def mark(result: Tree, current_project: str | None, capturing_folder) -> None:
    """Set the current-project and capturing-folder marks (FR-063)."""
    for project in result.projects:
        project.is_current = (current_project is not None
                              and fsops.same_folder(project.path, project.path.parent / current_project))
        for session in project.children:
            session.is_capturing = (capturing_folder is not None
                                    and fsops.same_folder(session.path, capturing_folder))


def check_action(action: str, path, capturing_folder, busy: bool = False) -> str | None:
    """Why a list action cannot run now, or None; evaluated when it is invoked (data-model.md).

    ``action``: ``capture_into``, ``export``, ``rename``, ``open_folder`` or ``refresh``. ``busy``: a rename
    dialog, an export or its summary is open.
    """
    if action != "refresh" and not os.path.isdir(path):
        return "error.folder_not_found"  # before every other check (FR-064)
    if busy:
        return "error.unavailable_busy"
    if capturing_folder is None:
        return None
    if action == "capture_into":
        return "error.unavailable_capturing"
    if action == "rename":
        if fsops.same_folder(path, capturing_folder):
            return "error.unavailable_capturing_folder"
        if fsops.same_folder(path, Path(capturing_folder).parent):
            return "error.unavailable_capturing_project"
    return None  # exporting the folder being captured is reported in the summary (FR-050)


def current_after_rename(save_dir, current_project: str | None, source, new_name: str) -> str | None:
    """The current project's name once ``source`` is renamed (FR-067); call before renaming."""
    if current_project is not None and fsops.same_folder(source, Path(save_dir) / current_project):
        return new_name
    return current_project
