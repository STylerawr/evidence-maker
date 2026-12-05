"""PDF geometry in millimetres, measured from the top left (contracts/file-layout.md "PDF")."""

from dataclasses import dataclass
from typing import NamedTuple

MARGIN = 10.0
HEADER = 8.0
FOOTER = 8.0
CAPTION = 6.0
_BASE_PIXELS = 1920

# images per page -> paper width, paper height, base image width
_PAPER = {1: (297.0, 210.0, 267.0), 2: (210.0, 297.0, 189.0), 3: (297.0, 420.0, 190.0)}


class Rect(NamedTuple):
    x: float
    y: float
    width: float
    height: float


@dataclass(frozen=True)
class Layout:
    per_page: int
    page_width: float
    page_height: float
    image_width: float

    @property
    def side_margin(self) -> float:
        return (self.page_width - self.image_width) / 2

    @property
    def slot_height(self) -> float:
        return (self.page_height - 2 * MARGIN - HEADER - FOOTER) / self.per_page

    def slot_top(self, index: int) -> float:
        return MARGIN + HEADER + index * self.slot_height

    def image_area(self, index: int) -> Rect:
        return Rect(self.side_margin, self.slot_top(index) + CAPTION, self.image_width, self.slot_height - CAPTION)


def layout(images_per_page: int) -> Layout:
    return Layout(images_per_page, *_PAPER[images_per_page])


def place(page: Layout, index: int, pixel_width: int, pixel_height: int, scale: float) -> Rect:
    """Where one image goes: the uniform scale by apparent size, shrunk to fit, never enlarged, centred."""
    area = page.image_area(index)
    per_pixel = page.image_width / _BASE_PIXELS / (scale or 1.0)
    width, height = pixel_width * per_pixel, pixel_height * per_pixel
    shrink = min(1.0, area.width / width, area.height / height)
    width, height = width * shrink, height * shrink
    return Rect(area.x + (area.width - width) / 2, area.y + (area.height - height) / 2, width, height)


def page_count(images: int, images_per_page: int) -> int:
    return -(-images // images_per_page)


def slot_of(image_index: int, images_per_page: int) -> tuple[int, int]:
    """``(page, slot)``, both from 0."""
    return divmod(image_index, images_per_page)


def caption(number: int, time: str) -> str:
    return f"Step {number}　{time}" if time else f"Step {number}"


def bookmark(number: int, time: str) -> str:
    return f"Step {number}  {time}" if time else f"Step {number}"
