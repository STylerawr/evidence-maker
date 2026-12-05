"""Non-destructive file operations (research R11). OS-specific primitives arrive as a ``FileOps`` argument."""

import os
import uuid
from datetime import datetime
from pathlib import Path
from typing import Callable

from . import naming


def list_names(folder) -> list[str]:
    return os.listdir(folder)


def same_folder(first, second) -> bool:
    """Also true for another spelling of the same folder, such as a different letter case on Mac."""
    try:
        return os.path.samefile(first, second)
    except OSError:
        return Path(first) == Path(second)


def create_file_exclusive(path, data: bytes) -> None:
    """Create ``path`` with ``data``; never overwrite, never leave a partial file."""
    handle = open(path, "xb")
    try:
        with handle:
            handle.write(data)
    except BaseException:
        os.unlink(path)
        raise


def make_dir(path) -> None:
    os.mkdir(path)


def create_with_free_name(parent, base: str, create: Callable[[Path], None], ext: str = "") -> Path:
    """Call ``create`` with the next free name until it stops raising ``FileExistsError``."""
    parent = Path(parent)
    clashed: list[str] = []
    while True:
        name = naming.next_free_name(base, list_names(parent) + clashed, ext)
        try:
            create(parent / name)
        except FileExistsError:
            if len(clashed) >= 1000:
                raise
            clashed.append(name)
        else:
            return parent / name


def make_dirs(path) -> list[Path]:
    """Create ``path`` and its missing parents one level at a time; return the levels created here.

    A failure removes those levels again and raises.
    """
    path = Path(path)
    missing = []
    current = path
    while not os.path.lexists(current) and current != current.parent:
        missing.append(current)
        current = current.parent
    created: list[Path] = []
    try:
        for level in reversed(missing):
            try:
                os.mkdir(level)
            except FileExistsError:
                if not os.path.isdir(level):
                    raise
            else:
                created.append(level)
        if not os.path.isdir(path):
            raise NotADirectoryError(20, "Not a directory", str(path))
    except BaseException:
        remove_created(created)
        raise
    return created


def remove_created(created, keep=None) -> None:
    """Remove folders made by ``make_dirs``, deepest first, ``rmdir`` only. ``keep`` is never removed."""
    for level in reversed(created):
        if keep is not None and Path(level) == Path(keep):
            continue
        try:
            os.rmdir(level)
        except OSError:
            pass


def make_unique_dir(parent, base: str) -> Path:
    return create_with_free_name(parent, base, make_dir)


def publish_pdf(ops, tmp, folder, base: str) -> Path:
    """Move ``tmp`` to ``<base>.pdf`` or ``<base>_N.pdf`` in ``folder`` without overwriting."""
    return create_with_free_name(folder, base, lambda final: ops.publish_noreplace(Path(tmp), final), ".pdf")


def rename_folder(ops, source, new_name: str) -> Path:
    source = Path(source)
    target = source.parent / new_name
    if new_name == source.name:
        return source
    if new_name.casefold() != source.name.casefold():
        ops.rename_noreplace(source, target)
        return target
    # Case-only rename: two steps through a unique temporary name, rolled back if the second fails.
    temporary = source.parent / f".~rename-{uuid.uuid4().hex}"
    ops.rename_noreplace(source, temporary)
    try:
        ops.rename_noreplace(temporary, target)
    except BaseException:
        ops.rename_noreplace(temporary, source)
        raise
    return target


def remove_empty_dir(path) -> bool:
    """``rmdir`` only. Returns False when the folder is already gone."""
    try:
        os.rmdir(path)
    except FileNotFoundError:
        return False
    return True


def folder_created(path) -> datetime:
    """Local creation time (research R16)."""
    info = os.stat(path)
    stamp = getattr(info, "st_birthtime", None)
    return datetime.fromtimestamp(info.st_ctime if stamp is None else stamp)
