"""Folder name rules and suffix allocation (data-model.md "Project")."""

from datetime import date, datetime

_FORBIDDEN = set('\\/:*?"<>|')
_RESERVED = {"CON", "PRN", "AUX", "NUL"} | {f"{p}{n}" for p in ("COM", "LPT") for n in range(1, 10)}


def validate_name(name: str) -> list[str]:
    """Return every reason id that rejects ``name``; empty when it is acceptable."""
    reasons = []
    if not name.strip():
        reasons.append("empty_or_blank")
    if any(ord(c) < 0x20 or ord(c) == 0x7F for c in name):
        reasons.append("control_char")
    if _FORBIDDEN.intersection(name):
        reasons.append("forbidden_char")
    if name and (name[-1].isspace() or name[-1] == "."):
        reasons.append("trailing_space_or_period")
    if name.split(".", 1)[0].strip().upper() in _RESERVED:
        reasons.append("reserved_name")
    return reasons


def is_duplicate(name: str, siblings, exclude: str | None = None) -> bool:
    """Case-insensitive clash check; ``exclude`` is the exact current name of a folder being renamed."""
    folded = name.casefold()
    return any(s != exclude and s.casefold() == folded for s in siblings)


def next_free_name(base: str, existing_names, ext: str = "") -> str:
    """``base + ext`` if free, else ``base_N + ext`` with the smallest free N from 2 (case-insensitive)."""
    taken = {n.casefold() for n in existing_names}
    candidate, n = base + ext, 2
    while candidate.casefold() in taken:
        candidate, n = f"{base}_{n}{ext}", n + 1
    return candidate


def default_project_name(today: date, existing_names) -> str:
    return next_free_name(today.strftime("%Y-%m-%d"), existing_names)


def session_folder_name(start: datetime, existing_names) -> str:
    return next_free_name(start.strftime("%H%M%S"), existing_names)
