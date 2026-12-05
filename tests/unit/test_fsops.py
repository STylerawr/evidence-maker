import os
from pathlib import Path
from types import SimpleNamespace

import pytest

from evidencemaker.core import fsops


class FakeOps:
    """FileOps that never overwrites; ``fail_on`` makes the n-th call raise."""

    def __init__(self, fail_on=None, error=PermissionError):
        self.calls = []
        self.fail_on, self.error = fail_on, error

    def rename_noreplace(self, src, dst):
        self.calls.append((Path(src).name, Path(dst).name))
        if len(self.calls) == self.fail_on:
            raise self.error("boom")
        if Path(dst).exists() and not os.path.samefile(src, dst):
            raise FileExistsError(dst)
        os.rename(src, dst)

    publish_noreplace = rename_noreplace


def test_exclusive_create_refuses_to_overwrite(tmp_path):
    path = tmp_path / "a.bin"
    fsops.create_file_exclusive(path, b"one")
    with pytest.raises(FileExistsError):
        fsops.create_file_exclusive(path, b"two")
    assert path.read_bytes() == b"one"


def test_failed_write_leaves_no_partial_file(tmp_path):
    path = tmp_path / "a.bin"
    with pytest.raises(TypeError):
        fsops.create_file_exclusive(path, "not bytes")
    assert not path.exists()


def test_mkdir_clash(tmp_path):
    fsops.make_dir(tmp_path / "d")
    with pytest.raises(FileExistsError):
        fsops.make_dir(tmp_path / "d")


def test_retry_takes_next_free_name(tmp_path):
    attempts = []

    def create(path):
        attempts.append(path.name)
        if len(attempts) < 3:
            raise FileExistsError(path)
        path.mkdir()

    assert fsops.create_with_free_name(tmp_path, "n", create).name == "n_3"
    assert attempts == ["n", "n_2", "n_3"]


def test_make_unique_dir(tmp_path):
    (tmp_path / "N").mkdir()
    assert fsops.make_unique_dir(tmp_path, "n").name == "n_2"


def test_publish_pdf_never_overwrites(tmp_path):
    (tmp_path / "S.PDF").write_bytes(b"old")
    tmp = tmp_path / ".~s.x.pdf.tmp"
    tmp.write_bytes(b"new")
    final = fsops.publish_pdf(FakeOps(), tmp, tmp_path, "s")
    assert final.name == "s_2.pdf" and final.read_bytes() == b"new"
    assert (tmp_path / "S.PDF").read_bytes() == b"old" and not tmp.exists()


def test_publish_pdf_retries_on_file_exists(tmp_path):
    tmp = tmp_path / ".~s.x.pdf.tmp"
    tmp.write_bytes(b"new")
    ops = FakeOps(fail_on=1, error=FileExistsError)
    assert fsops.publish_pdf(ops, tmp, tmp_path, "s").name == "s_2.pdf"


def test_rename_folder(tmp_path):
    (tmp_path / "a").mkdir()
    ops = FakeOps()
    assert fsops.rename_folder(ops, tmp_path / "a", "b").name == "b"
    assert ops.calls == [("a", "b")]


def test_rename_folder_refuses_existing_destination(tmp_path):
    (tmp_path / "a").mkdir()
    (tmp_path / "b").mkdir()
    with pytest.raises(FileExistsError):
        fsops.rename_folder(FakeOps(), tmp_path / "a", "b")
    assert (tmp_path / "a").is_dir()


def test_case_only_rename_goes_through_a_temporary_name(tmp_path):
    (tmp_path / "abc").mkdir()
    ops = FakeOps()
    fsops.rename_folder(ops, tmp_path / "abc", "ABC")
    assert len(ops.calls) == 2 and ops.calls[1][1] == "ABC"
    assert os.listdir(tmp_path) == ["ABC"]


def test_case_only_rename_rolls_back(tmp_path):
    (tmp_path / "abc").mkdir()
    with pytest.raises(PermissionError):
        fsops.rename_folder(FakeOps(fail_on=2), tmp_path / "abc", "ABC")
    assert os.listdir(tmp_path) == ["abc"]


def test_remove_empty_dir_is_never_recursive(tmp_path):
    folder = tmp_path / "d"
    folder.mkdir()
    (folder / "f").write_bytes(b"x")
    with pytest.raises(OSError):
        fsops.remove_empty_dir(folder)
    assert (folder / "f").exists()


def test_remove_empty_dir_skips_missing_folder(tmp_path):
    assert fsops.remove_empty_dir(tmp_path / "gone") is False


def test_folder_created_prefers_birthtime(monkeypatch, tmp_path):
    # Replace os only inside fsops: patching os.stat itself breaks pytest's own file checks.
    # Timestamps near the epoch make datetime.fromtimestamp fail on Windows, so use recent ones.
    birth, change = 1_700_000_000.0, 1_700_000_500.0
    monkeypatch.setattr(fsops, "os", SimpleNamespace(stat=lambda p: SimpleNamespace(st_birthtime=birth, st_ctime=change)))
    assert fsops.folder_created(tmp_path).timestamp() == birth
    monkeypatch.setattr(fsops, "os", SimpleNamespace(stat=lambda p: SimpleNamespace(st_ctime=change)))
    assert fsops.folder_created(tmp_path).timestamp() == change
