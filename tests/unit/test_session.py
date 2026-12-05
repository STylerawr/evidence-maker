import os
import shutil
import threading
from datetime import datetime
from types import SimpleNamespace

import pytest

from evidencemaker.core import imagemeta
from evidencemaker.core.session import CaptureSession, CaptureWorker, StartRefused

GRANTED = {"screen_recording": True, "accessibility": True}
START = datetime(2026, 11, 29, 13, 6, 12)


def press(second=0, kind="capture"):
    return SimpleNamespace(kind=kind, time=START.replace(second=second))


def ok(color=(1, 2, 3), scale=1.5):
    from PIL import Image

    return SimpleNamespace(image=Image.new("RGB", (8, 6), color), scale=scale, cursor_in_image=None, error=None)


def failed(error="no_active_window"):
    return SimpleNamespace(image=None, scale=1.0, cursor_in_image=None, error=error)


@pytest.fixture
def project(tmp_path):
    folder = tmp_path / "P"
    folder.mkdir()
    return folder


@pytest.mark.parametrize("path", [None, "gone", "file"])
def test_missing_project_is_refused_first(tmp_path, path):
    (tmp_path / "file").write_bytes(b"")
    target = None if path is None else tmp_path / path
    with pytest.raises(StartRefused) as caught:
        CaptureSession.start(target, {"screen_recording": False, "accessibility": False}, START)
    assert caught.value.key == "error.project_not_found"


def test_missing_permission_is_refused_and_creates_nothing(project):
    with pytest.raises(StartRefused) as caught:
        CaptureSession.start(project, {"screen_recording": True, "accessibility": False}, START)
    assert caught.value.key == "error.permission_missing"
    assert caught.value.fields == {"permissions": ["accessibility"]}
    assert os.listdir(project) == []


def test_start_creates_the_time_folder_with_suffix(project):
    first = CaptureSession.start(project, GRANTED, START)
    second = CaptureSession.start(project, GRANTED, START)
    assert (first.folder.name, second.folder.name) == ("130612", "130612_2")
    assert (first.project, first.next_seq, first.shots, first.failed) == (project, 1, 0, 0)


def test_sequence_follows_queue_order_and_only_successes(project):
    session = CaptureSession.start(project, GRANTED, START)
    assert session.handle_result(press(13), ok()) is None
    assert session.handle_result(press(14), failed()) == "no_active_window"
    assert session.handle_result(press(14), ok()) is None
    assert sorted(os.listdir(session.folder)) == ["0001_130613.png", "0002_130614.png"]
    assert (session.shots, session.failed, session.next_seq) == (2, 1, 3)
    assert imagemeta.read_scale(session.folder / "0001_130613.png") == 1.5


def test_existing_file_is_never_overwritten(project):
    session = CaptureSession.start(project, GRANTED, START)
    (session.folder / "0001_130613.png").write_bytes(b"mine")
    assert session.handle_result(press(13), ok()) is None
    assert (session.folder / "0001_130613.png").read_bytes() == b"mine"
    assert (session.folder / "0002_130613.png").exists() and session.next_seq == 3


def test_vanished_folder_is_a_failure(project):
    session = CaptureSession.start(project, GRANTED, START)
    shutil.rmtree(session.folder)
    assert "FileNotFoundError" in session.handle_result(press(), ok())
    assert (session.shots, session.failed, session.next_seq) == (0, 1, 1)


def test_unencodable_image_is_a_failure_without_a_file(project):
    session = CaptureSession.start(project, GRANTED, START)
    broken = SimpleNamespace(image=object(), scale=1.0, cursor_in_image=None, error=None)
    assert session.handle_result(press(), broken)
    assert os.listdir(session.folder) == [] and session.failed == 1


def test_zero_shot_stop_removes_the_folder_only_when_empty(project):
    session = CaptureSession.start(project, GRANTED, START)
    session.stop()
    assert os.listdir(project) == []
    session = CaptureSession.start(project, GRANTED, START)
    (session.folder / "note.txt").write_bytes(b"x")
    with pytest.raises(OSError):
        session.stop()
    assert (session.folder / "note.txt").exists()


def test_stop_with_shots_keeps_the_folder(project):
    session = CaptureSession.start(project, GRANTED, START)
    session.handle_result(press(), ok())
    session.stop()
    assert session.folder.is_dir()


def test_stop_with_a_vanished_folder_deletes_nothing(project):
    session = CaptureSession.start(project, GRANTED, START)
    session.folder.rmdir()
    session.stop()
    assert project.is_dir()


def test_result_after_stop_is_ignored(project):
    session = CaptureSession.start(project, GRANTED, START)
    session.stop()
    assert session.handle_result(press(), ok()) is None
    assert os.listdir(project) == [] and (session.shots, session.failed) == (0, 0)


def test_queued_presses_are_completed_before_stop(project):
    session = CaptureSession.start(project, GRANTED, START)
    gate, outcomes = threading.Event(), []

    def capture(item):
        gate.wait(5)
        return ok()

    worker = CaptureWorker(session, capture, outcomes.append)
    for second in range(5):
        worker.submit(press(second))
    threading.Timer(0.05, gate.set).start()
    worker.close()
    session.stop()
    assert session.shots == 5 and outcomes == [None] * 5
    assert sorted(os.listdir(session.folder))[0] == "0001_130600.png"


def test_a_raising_capturer_counts_as_a_failure(project):
    session = CaptureSession.start(project, GRANTED, START)
    outcomes = []

    def capture(item):
        raise RuntimeError("boom")

    worker = CaptureWorker(session, capture, outcomes.append)
    worker.submit(press())
    worker.close()
    assert session.failed == 1 and "boom" in outcomes[0]


def test_session_does_not_load_pillow_at_import():
    import subprocess
    import sys

    code = "import sys, evidencemaker.core.session, evidencemaker.app; sys.exit('PIL' in sys.modules)"
    assert subprocess.run([sys.executable, "-c", code]).returncode == 0


def test_closing_waits_for_every_queued_press_however_long_it_takes(project, monkeypatch):
    """A slow backlog must not be cut off: those presses would vanish without being counted."""
    joins = []
    original = threading.Thread.join

    def join(thread, timeout=None):
        if thread.name == "capture":
            joins.append(timeout)
        return original(thread, timeout)

    monkeypatch.setattr(threading.Thread, "join", join)
    session = CaptureSession.start(project, GRANTED, START)
    worker = CaptureWorker(session, lambda item: ok(), lambda cause: None)
    worker.submit(press())
    worker.close()
    assert joins == [None] and session.shots == 1


@pytest.mark.parametrize("kind, cursor, red", [("red", (40, 40), True), ("capture", (40, 40), False),
                                               ("red", None, False)])
def test_only_a_red_press_inside_the_window_draws_the_circle(project, kind, cursor, red):
    from PIL import Image

    session = CaptureSession.start(project, GRANTED, START)
    result = SimpleNamespace(image=Image.new("RGB", (80, 80), "white"), scale=1.0, cursor_in_image=cursor,
                             error=None)
    assert session.handle_result(press(13, kind), result) is None
    with Image.open(session.folder / "0001_130613.png") as saved:
        colours = [colour for _, colour in saved.convert("RGB").getcolors(10000)]
    assert ((255, 0, 0) in colours) is red


def test_the_saved_observer_sees_each_saved_png_only(project):
    session = CaptureSession.start(project, GRANTED, START)
    seen = []
    session.on_saved = lambda item, path: seen.append((item.time.second, path.name, path.is_file()))
    session.handle_result(press(13), ok())
    session.handle_result(press(14), failed())
    session.handle_result(press(15), ok())
    assert seen == [(13, "0001_130613.png", True), (15, "0002_130615.png", True)]


def test_a_failing_saved_observer_does_not_turn_a_saved_png_into_a_failure(project):
    session = CaptureSession.start(project, GRANTED, START)

    def observer(item, path):
        raise OSError("timing log not writable")

    session.on_saved = observer
    assert session.handle_result(press(13), ok()) is None
    assert (session.shots, session.failed) == (1, 0)
