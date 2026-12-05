"""PNG names and the display scale kept in the pHYs chunk (research R6). Pillow is imported lazily."""

import io
import os
import re
from datetime import datetime
from pathlib import Path

_NAME = re.compile(r"[0-9]{4}_([0-9]{2})([0-9]{2})([0-9]{2})\.png", re.IGNORECASE)


def is_png(name: str) -> bool:
    return name.lower().endswith(".png")


def file_name(sequence: int, time: datetime) -> str:
    return f"{sequence:04d}_{time:%H%M%S}.png"


def parse_name(name: str) -> str:
    """``HH:MM:SS`` from ``NNNN_HHMMSS.png``, or an empty string."""
    match = _NAME.fullmatch(name)
    if not match:
        return ""
    hour, minute, second = (int(part) for part in match.groups())
    if hour > 23 or minute > 59 or second > 59:
        return ""
    return ":".join(match.groups())


def list_pngs(folder) -> list[Path]:
    with os.scandir(folder) as entries:
        names = [e.name for e in entries if is_png(e.name) and e.is_file()]
    return [Path(folder) / name for name in sorted(names)]


def encode_png(image, scale: float) -> bytes:
    """PNG bytes with pHYs = 96 x scale DPI; pixels are not changed."""
    buffer = io.BytesIO()
    image.save(buffer, "PNG", dpi=(96 * scale, 96 * scale))
    return buffer.getvalue()


def scale_of(image) -> float:
    dpi = image.info.get("dpi")
    if not dpi or dpi[0] <= 0:
        return 1.0
    # pHYs stores whole pixels per metre, so round away the conversion error.
    return round(float(dpi[0]) / 96, 2) or 1.0


def read_scale(path) -> float:
    from PIL import Image

    with Image.open(path) as image:
        return scale_of(image)
