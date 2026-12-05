import hashlib
import os
import re

import pytest

from evidencemaker.core import fsops
from evidencemaker.core.pdf_export import ExportJob


class Ops:
    def publish_noreplace(self, source, target):
        os.link(source, target)
        os.unlink(source)


@pytest.fixture
def pages(monkeypatch):
    """Record what is drawn, while the real canvas still writes the file."""
    from reportlab.pdfgen import canvas

    log = {"texts": [], "bookmarks": [], "images": 0, "pages": 0, "targets": []}
    original = canvas.Canvas

    class Spy(original):
        def __init__(self, target, *args, **kwargs):
            log["targets"].append(getattr(target, "name", target))
            super().__init__(target, *args, **kwargs)

        def drawString(self, x, y, text, *args, **kwargs):
            log["texts"].append(text)
            return super().drawString(x, y, text, *args, **kwargs)

        def drawRightString(self, x, y, text, *args, **kwargs):
            log["texts"].append(text)
            return super().drawRightString(x, y, text, *args, **kwargs)

        def drawCentredString(self, x, y, text, *args, **kwargs):
            log["texts"].append(text)
            return super().drawCentredString(x, y, text, *args, **kwargs)

        def addOutlineEntry(self, title, key, level=0, closed=None):
            log["bookmarks"].append((title, level))
            return super().addOutlineEntry(title, key, level, closed)

        def drawImage(self, *args, **kwargs):
            log["images"] += 1
            return super().drawImage(*args, **kwargs)

        def showPage(self):
            log["pages"] += 1
            return super().showPage()

    monkeypatch.setattr(canvas, "Canvas", Spy)
    return log


@pytest.fixture
def session(tmp_path, png_factory):
    def make(name="130612", files=3, project="案件A"):
        folder = tmp_path / "save" / project / name
        folder.mkdir(parents=True)
        for index in range(1, files + 1):
            png_factory(folder / f"{index:04d}_1306{index:02d}.png", size=(64 + index, 48))
        return folder

    return make


def digests(folder):
    return {p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in folder.glob("*.png")}


def run(job, **callbacks):
    job.run(**callbacks)
    return job


def test_pages_texts_bookmarks_and_name(session, pages):
    folder = session(files=0)
    from PIL import Image

    for shade, name in enumerate(("0001_130601.png", "0003_130603.png", "extra.PNG")):
        Image.new("RGB", (80, 60), (10, 200, 90 * shade)).save(folder / name, "PNG")  # identical ones are shared
    before = digests(folder)
    job = run(ExportJob.for_session(folder, None, 2, Ops()))
    assert job.done == [(folder, "130612.pdf")] and not job.failed and not job.skipped
    assert (pages["pages"], pages["images"]) == (2, 3)
    assert pages["bookmarks"] == [("Step 1  13:06:01", 0), ("Step 2  13:06:03", 0), ("Step 3", 0)]
    created = fsops.folder_created(folder).strftime("%Y-%m-%d")
    assert pages["texts"] == ["案件A / 130612", created, "Step 1　13:06:01", "Step 2　13:06:03", "1 / 2",
                              "案件A / 130612", created, "Step 3", "2 / 2"]
    assert os.path.basename(pages["targets"][0]).startswith(".~130612.") and pages["targets"][0].endswith(".pdf.tmp")
    data = (folder / "130612.pdf").read_bytes()
    assert data.startswith(b"%PDF") and data.count(b"/DCTDecode") == 3 and b"/ASCII85Decode /DCTDecode" not in data
    assert b"/UseOutlines" in data
    assert digests(folder) == before and not list(folder.glob(".~*"))


def test_images_keep_their_pixel_size_and_use_jpeg_444(session, monkeypatch):
    from PIL import Image

    folder = session(files=1)
    saved = []
    original = Image.Image.save

    def save(image, target, format=None, **options):
        if format == "JPEG":
            saved.append((image.size, image.mode, options))
        return original(image, target, format, **options)

    monkeypatch.setattr(Image.Image, "save", save)
    run(ExportJob.for_session(folder, None, 1, Ops()))
    assert saved == [((65, 48), "RGB", {"quality": 90, "subsampling": 0})]
    assert re.search(rb"/Width 65\b", (folder / "130612.pdf").read_bytes())


def test_later_exports_never_overwrite(session):
    folder = session(files=1)
    (folder / "130612.PDF").write_bytes(b"mine")
    run(ExportJob.for_session(folder, None, 2, Ops()))
    job = run(ExportJob.for_session(folder, None, 2, Ops()))
    assert job.done[0][1] == "130612_3.pdf"
    assert (folder / "130612.PDF").read_bytes() == b"mine" and (folder / "130612_2.pdf").exists()


def test_stale_temporaries_are_removed(session):
    folder = session(files=1)
    (folder / ".~130612.dead.pdf.tmp").write_bytes(b"crash")
    (folder / "note.tmp").write_bytes(b"keep")
    run(ExportJob.for_session(folder, None, 2, Ops()))
    assert not (folder / ".~130612.dead.pdf.tmp").exists() and (folder / "note.tmp").exists()


def test_targets_and_skips_are_decided_at_start(session):
    first = session("100000", files=1)
    empty = session("110000", files=0)
    active = session("120000", files=2)
    (first.parent / "note.txt").write_bytes(b"")
    job = ExportJob.for_project(first.parent, active, 2, Ops())
    late = session("130000", files=1)
    assert job.targets == [first]
    assert job.skipped == [(empty, "no_images"), (active, "capturing")]
    run(job)
    assert [f for f, _ in job.done] == [first] and not list(late.glob("*.pdf"))


@pytest.mark.parametrize("files, capturing, reason", [(0, False, "no_images"), (1, True, "capturing"),
                                                      (0, True, "capturing")])
def test_single_folder_skip(session, files, capturing, reason):
    folder = session(files=files)
    job = run(ExportJob.for_session(folder, folder if capturing else None, 2, Ops()))
    assert job.skipped == [(folder, reason)] and not job.targets and not list(folder.glob("*.pdf"))


def test_a_failing_folder_does_not_stop_the_others(session):
    bad = session("100000", files=1)
    (bad / "0002_100000.png").write_bytes(b"not a png")
    good = session("110000", files=1)
    failures = []
    job = run(ExportJob.for_project(bad.parent, None, 2, Ops()), on_failed=lambda f, r: failures.append((f, r)))
    assert [f for f, _ in job.done] == [good] and [f for f, _ in job.failed] == [bad]
    assert failures == job.failed and job.failed[0][1]
    assert not list(bad.glob("*.pdf")) and not list(bad.glob(".~*"))


def test_publish_failure_removes_the_temporary(session):
    class Broken:
        def publish_noreplace(self, source, target):
            raise PermissionError(13, "Permission denied")

    folder = session(files=1)
    job = run(ExportJob.for_session(folder, None, 2, Broken()))
    assert job.failed == [(folder, "Permission denied")] and sorted(os.listdir(folder)) == ["0001_130601.png"]


def test_cancel_between_images_keeps_finished_pdfs(session):
    first = session("100000", files=2)
    second = session("110000", files=3)
    third = session("120000", files=1)
    job = ExportJob.for_project(first.parent, None, 2, Ops())
    written = []

    def progress(index, total, folder, image):
        if folder == second and image == 1:
            job.cancel()

    job.run(progress=progress, on_pdf=written.append)
    assert job.canceled and [f for f, _ in job.done] == [first] and not job.failed
    assert written == [first / "100000.pdf"]
    assert not list(second.glob("*.pdf")) and not list(second.glob(".~*")) and not list(third.glob("*.pdf"))


def test_cancel_during_the_last_image_still_publishes_nothing(session):
    folder = session(files=2)
    job = ExportJob.for_session(folder, None, 2, Ops())
    job.run(progress=lambda index, total, f, image: image == 2 and job.cancel())
    assert not job.done and sorted(os.listdir(folder)) == ["0001_130601.png", "0002_130602.png"]


def test_japanese_text_needs_a_font_even_without_system_fonts(session, monkeypatch):
    from evidencemaker.core import pdf_export

    monkeypatch.setattr(pdf_export, "_FONT_FILES", ())
    monkeypatch.setattr(pdf_export, "_font_name", None)
    folder = session(files=1)
    run(ExportJob.for_session(folder, None, 2, Ops()))
    assert b"HeiseiKakuGo-W5" in (folder / "130612.pdf").read_bytes()


def test_export_module_loads_no_heavy_library():
    import subprocess
    import sys

    code = ("import sys, evidencemaker.core.pdf_export, evidencemaker.core.tree; "
            "sys.exit('PIL' in sys.modules or 'reportlab' in sys.modules)")
    assert subprocess.run([sys.executable, "-c", code]).returncode == 0


def test_a_long_header_is_shortened_to_leave_room_for_the_date(session, pages):
    folder = session(files=1, project="長" * 70)
    run(ExportJob.for_session(folder, None, 2, Ops()))
    header = pages["texts"][0]
    assert header.endswith("…") and len(header) < 70


def test_the_capturing_folder_is_recognised_through_another_spelling(session, tmp_path):
    folder = session(files=1)
    spelling = folder.parent / ".." / folder.parent.name / folder.name
    assert str(spelling) != str(folder)
    job = ExportJob.for_session(folder, spelling, 2, Ops())
    assert job.skipped == [(folder, "capturing")]


def test_the_capturing_folder_is_recognised_through_a_symbolic_link(session, tmp_path):
    folder = session(files=1)
    # On Windows this needs administrator rights (or Developer Mode): run the tests as administrator.
    (tmp_path / "alias").symlink_to(folder, target_is_directory=True)
    job = ExportJob.for_session(folder, tmp_path / "alias", 2, Ops())
    assert job.skipped == [(folder, "capturing")]


def test_the_cause_of_a_failure_names_the_exception_class(session):
    folder = session(files=1)
    (folder / "0001_130601.png").write_bytes(b"broken")
    job = run(ExportJob.for_session(folder, None, 2, Ops()))
    assert job.causes[folder].startswith("UnidentifiedImageError: ")
