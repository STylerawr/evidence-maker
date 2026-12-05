"""PDF export of session folders (research R10, data-model.md "ExportJob"). ReportLab and Pillow are lazy."""

import io
import os
import threading
import uuid
from pathlib import Path

from . import fsops, imagemeta, pdf_layout

# Tried in order; a path that does not exist on this OS is simply skipped.
_FONT_FILES = (
    ("meiryo.ttc", 0), ("YuGothM.ttc", 0), ("msgothic.ttc", 0),
    ("/System/Library/Fonts/Supplemental/Arial Unicode.ttf", 0),
)
_FALLBACK_FONT = "HeiseiKakuGo-W5"
_font_name: str | None = None
_font_lock = threading.Lock()


class _Canceled(Exception):
    pass


def _font() -> str:
    """Register once a font with Japanese coverage and return its name."""
    global _font_name
    with _font_lock:
        if _font_name is None:
            from reportlab.pdfbase import pdfmetrics
            from reportlab.pdfbase.cidfonts import UnicodeCIDFont
            from reportlab.pdfbase.ttfonts import TTFont

            windows_fonts = Path(os.environ.get("WINDIR", r"C:\Windows")) / "Fonts"
            for file, index in _FONT_FILES:
                path = Path(file) if os.path.isabs(file) else windows_fonts / file
                if not path.is_file():
                    continue
                try:
                    pdfmetrics.registerFont(TTFont("EvidenceMakerBody", str(path), subfontIndex=index))
                except Exception:
                    continue  # an unsupported font file: try the next one
                _font_name = "EvidenceMakerBody"
                break
            else:
                pdfmetrics.registerFont(UnicodeCIDFont(_FALLBACK_FONT))
                _font_name = _FALLBACK_FONT
        return _font_name


def _jpeg(path):
    """``(JPEG buffer, pixel size, display scale)``; the PNG file is only read."""
    from PIL import Image

    with Image.open(path) as image:
        scale = imagemeta.scale_of(image)
        size = image.size
        if image.mode in ("RGBA", "LA", "PA") or "transparency" in image.info:
            layered = image.convert("RGBA")
            rgb = Image.new("RGB", size, (255, 255, 255))
            rgb.paste(layered, mask=layered.getchannel("A"))
        else:
            rgb = image.convert("RGB")
    buffer = io.BytesIO()
    rgb.save(buffer, "JPEG", quality=90, subsampling=0)
    buffer.seek(0)
    return buffer, size, scale


def _fit(pdf, text: str, font: str, size: float, width: float) -> str:
    if pdf.stringWidth(text, font, size) <= width:
        return text
    while text and pdf.stringWidth(text + "…", font, size) > width:
        text = text[:-1]
    return text + "…"


class ExportJob:
    """Targets and skips are fixed when the job is made; ``run`` may be on any thread, ``cancel`` on another."""

    def __init__(self, folders, capturing, images_per_page: int, ops):
        self.images_per_page, self.ops = images_per_page, ops
        self.targets: list[Path] = []
        self.skipped: list[tuple[Path, str]] = []
        self.done: list[tuple[Path, str]] = []
        self.failed: list[tuple[Path, str]] = []
        self.causes: dict[Path, str] = {}  # for the error log: exception class and message
        self._cancel = threading.Event()
        for folder in map(Path, folders):
            if capturing is not None and fsops.same_folder(folder, capturing):
                self.skipped.append((folder, "capturing"))
                continue
            try:
                if not imagemeta.list_pngs(folder):
                    self.skipped.append((folder, "no_images"))
                    continue
            except OSError:
                pass  # reported as a failure when the export reaches it
            self.targets.append(folder)

    @classmethod
    def for_session(cls, folder, capturing, images_per_page, ops) -> "ExportJob":
        return cls([folder], capturing, images_per_page, ops)

    @classmethod
    def for_project(cls, project, capturing, images_per_page, ops) -> "ExportJob":
        with os.scandir(project) as entries:
            names = sorted(e.name for e in entries if e.is_dir())
        return cls([Path(project) / n for n in names], capturing, images_per_page, ops)

    def cancel(self) -> None:
        self._cancel.set()

    @property
    def canceled(self) -> bool:
        return self._cancel.is_set()

    def run(self, progress=None, on_pdf=None, on_failed=None) -> None:
        """``progress(folder index, folder count, folder, images drawn)``; ``on_pdf(path)``;
        ``on_failed(folder, reason)``.
        """
        for index, folder in enumerate(self.targets):
            if self.canceled:
                return
            report = None
            if progress is not None:
                report = lambda image, index=index, folder=folder: progress(index, len(self.targets), folder, image)
                report(0)
            try:
                pdf = self._export(folder, report)
            except _Canceled:
                return
            except Exception as error:  # one folder's failure must not stop the others (FR-051)
                reason = getattr(error, "strerror", None) or str(error) or type(error).__name__
                self.failed.append((folder, reason))
                self.causes[folder] = f"{type(error).__name__}: {error}"
                if on_failed is not None:
                    on_failed(folder, reason)
            else:
                self.done.append((folder, pdf.name))
                if on_pdf is not None:
                    on_pdf(pdf)

    def _check_cancel(self) -> None:
        if self.canceled:
            raise _Canceled

    def _export(self, folder: Path, report) -> Path:
        for name in os.listdir(folder):
            if name.startswith(".~") and name.lower().endswith(".pdf.tmp"):
                os.unlink(folder / name)  # only a crash leaves these behind
        images = imagemeta.list_pngs(folder)
        if not images:
            raise ValueError("no images")
        temporary = folder / f".~{folder.name}.{uuid.uuid4().hex[:8]}.pdf.tmp"
        handle = open(temporary, "xb")
        try:
            with handle:
                self._write(handle, folder, images, report)
            self._check_cancel()
            return fsops.publish_pdf(self.ops, temporary, folder, folder.name)
        finally:
            if os.path.lexists(temporary):
                os.unlink(temporary)

    def _write(self, handle, folder: Path, images, report) -> None:
        from reportlab import rl_config
        from reportlab.lib.units import mm
        from reportlab.lib.utils import ImageReader
        from reportlab.pdfgen import canvas

        rl_config.useA85 = 0  # keep the JPEG data binary
        font = _font()
        page = pdf_layout.layout(self.images_per_page)
        height = page.page_height
        pages = pdf_layout.page_count(len(images), page.per_page)
        header = f"{folder.parent.name} / {folder.name}"
        created = fsops.folder_created(folder).strftime("%Y-%m-%d")
        left, right = page.side_margin, page.page_width - page.side_margin
        pdf = canvas.Canvas(handle, pagesize=(page.page_width * mm, height * mm))
        pdf.setTitle(header)
        for index, path in enumerate(images):
            self._check_cancel()
            number = index + 1
            sheet, slot = pdf_layout.slot_of(index, page.per_page)
            if slot == 0:
                pdf.setFont(font, 9)
                baseline = (height - pdf_layout.MARGIN - 5) * mm
                room = (right - left - 4) * mm - pdf.stringWidth(created, font, 9)
                pdf.drawString(left * mm, baseline, _fit(pdf, header, font, 9, room))
                pdf.drawRightString(right * mm, baseline, created)
            time = imagemeta.parse_name(path.name)
            top = page.slot_top(slot)
            pdf.setFont(font, 10)
            pdf.drawString(left * mm, (height - top - 4.5) * mm, pdf_layout.caption(number, time))
            key = f"step{number}"
            pdf.bookmarkPage(key, fit="XYZ", left=0, top=(height - top) * mm)
            pdf.addOutlineEntry(pdf_layout.bookmark(number, time), key, level=0)
            buffer, size, scale = _jpeg(path)
            rect = pdf_layout.place(page, slot, size[0], size[1], scale)
            pdf.drawImage(ImageReader(buffer), rect.x * mm, (height - rect.y - rect.height) * mm,
                          rect.width * mm, rect.height * mm)
            if report is not None:
                report(number)
            if slot == page.per_page - 1 or number == len(images):
                pdf.setFont(font, 9)
                pdf.drawCentredString(page.page_width / 2 * mm, (pdf_layout.MARGIN + 3) * mm,
                                      f"{sheet + 1} / {pages}")
                pdf.showPage()
        pdf.showOutline()
        self._check_cancel()
        pdf.save()
