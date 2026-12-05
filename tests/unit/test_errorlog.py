import logging
from datetime import datetime

from evidencemaker.core.errorlog import ErrorLog


def test_entry_format(tmp_path):
    log = ErrorLog(tmp_path / "sub" / "errors.log")
    log.log_error("capture", "C:\\x\\y", OSError(28, "No space left"))
    log.close()
    line = (tmp_path / "sub" / "errors.log").read_text(encoding="utf-8").rstrip("\n")
    time, operation, target, cause = line.split("\t")
    assert datetime.fromisoformat(time).utcoffset() is not None
    assert (operation, target) == ("capture", "C:\\x\\y")
    assert cause.startswith("OSError:") and "No space left" in cause


def test_multiline_cause_stays_one_entry(tmp_path):
    log = ErrorLog(tmp_path / "errors.log")
    log.log_error("export_pdf", "t", "a\nb\tc")
    log.close()
    assert len((tmp_path / "errors.log").read_text(encoding="utf-8").splitlines()) == 1


def test_rotation_drops_oldest_entries(tmp_path):
    log = ErrorLog(tmp_path / "errors.log", max_bytes=400)
    for i in range(100):
        log.log_error("capture", f"target-{i:03}", "cause")
    log.close()
    files = sorted(p.name for p in tmp_path.iterdir())
    assert files == ["errors.log", "errors.log.1"]
    text = "".join((tmp_path / f).read_text(encoding="utf-8") for f in files)
    assert "target-099" in text and "target-000" not in text
    assert all((tmp_path / f).stat().st_size <= 400 for f in files)


def test_failing_handler_is_swallowed(tmp_path):
    (tmp_path / "file").write_bytes(b"")
    log = ErrorLog(tmp_path / "file" / "errors.log")
    log.log_error("capture", "t", "c")
    assert logging.raiseExceptions is False
