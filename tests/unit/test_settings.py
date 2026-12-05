import json
import os
from pathlib import Path

import pytest

from evidencemaker.core import settings as st
from evidencemaker.core.errorlog import ErrorLog
from evidencemaker.core.keyspec import KeyBinding

KEY = KeyBinding("win", "mouse", 4, "Mouse side button 1")


def make(save_dir, **changes):
    return st.Settings(**{"save_dir": Path(save_dir), "capture_key": KEY, **changes})


@pytest.fixture
def log(tmp_path):
    errorlog = ErrorLog(tmp_path / "errors.log")
    yield errorlog
    errorlog.close()


def test_defaults(tmp_path):
    s = st.Settings(save_dir=tmp_path)
    assert (s.capture_key, s.red_circle_key, s.images_per_page, s.language, s.current_project) == (
        None, None, 2, "en", None)


def test_save_and_load_round_trip(tmp_path, settings_dir, log):
    saved = st.save(make(tmp_path / "a" / "b", images_per_page=3, language="ja"), None, settings_dir)
    data = json.loads((settings_dir / "settings.json").read_text(encoding="utf-8"))
    assert data["schema_version"] == 1 and set(data) == {
        "schema_version", "save_dir", "capture_key", "red_circle_key", "images_per_page", "language",
        "current_project"}
    assert st.load(settings_dir, "win", log) == saved
    assert (tmp_path / "a" / "b").is_dir()
    assert os.listdir(tmp_path / "a" / "b") == [] and os.listdir(settings_dir) == ["settings.json"]


def test_missing_file_is_not_set_up_and_not_logged(settings_dir, log, tmp_path):
    assert st.load(settings_dir, "win", log) is None
    assert not (tmp_path / "errors.log").exists()


VALID = {"schema_version": 1, "save_dir": "/x", "capture_key": KEY.to_json(), "red_circle_key": None,
         "images_per_page": 2, "language": "en", "current_project": None}


@pytest.mark.parametrize("content", [
    "{", "[]", "null",
    *[json.dumps({**VALID, **change}) for change in [
        {"schema_version": 2}, {"schema_version": True}, {"save_dir": ""}, {"save_dir": 1},
        {"capture_key": None}, {"capture_key": {"os": "win"}}, {"red_circle_key": 3}, {"images_per_page": 4},
        {"images_per_page": True}, {"language": "fr"}, {"current_project": 1}]],
    *[json.dumps({k: v for k, v in VALID.items() if k != missing}) for missing in VALID],
])
def test_invalid_file_is_treated_as_not_set_up_logged_and_kept(settings_dir, log, tmp_path, content):
    (settings_dir / "settings.json").write_text(content, encoding="utf-8")
    assert st.load(settings_dir, "win", log) is None
    assert "load_settings" in (tmp_path / "errors.log").read_text(encoding="utf-8")
    assert (settings_dir / "settings.json").read_text(encoding="utf-8") == content


def test_unknown_fields_are_dropped_and_foreign_keys_unregistered(settings_dir, log, tmp_path):
    data = {**VALID, "extra": 1, "red_circle_key": {"os": "mac", "kind": "key", "code": 1, "label": "S"}}
    (settings_dir / "settings.json").write_text(json.dumps(data), encoding="utf-8")
    loaded = st.load(settings_dir, "win", log)
    assert loaded.capture_key == KEY and loaded.red_circle_key is None
    st.write(loaded, settings_dir)
    assert "extra" not in json.loads((settings_dir / "settings.json").read_text(encoding="utf-8"))
    assert st.load(settings_dir, "mac", log).capture_key is None


def test_missing_capture_key_rejects_alone(tmp_path, settings_dir):
    with pytest.raises(st.SaveError) as caught:
        st.save(make(tmp_path / "new", capture_key=None), None, settings_dir)
    assert caught.value.key == "error.no_capture_key" and caught.value.cause is None
    assert not (tmp_path / "new").exists() and os.listdir(settings_dir) == []


def test_same_key_in_both_slots_is_rejected(tmp_path, settings_dir):
    with pytest.raises(st.SaveError) as caught:
        st.save(make(tmp_path / "new", red_circle_key=KEY), None, settings_dir)
    assert caught.value.key == "reason.same_as_other_key" and caught.value.cause is None


def test_step_2_failure_removes_only_created_folders(tmp_path, settings_dir, monkeypatch):
    (tmp_path / "keep").mkdir()
    real = os.mkdir

    def mkdir(path, *args):
        if Path(path).name == "c":
            raise PermissionError(13, "denied")
        real(path, *args)

    monkeypatch.setattr(st.os, "mkdir", mkdir)
    with pytest.raises(st.SaveError) as caught:
        st.save(make(tmp_path / "keep" / "a" / "b" / "c"), None, settings_dir)
    assert caught.value.key == "error.cannot_create_save_dir" and caught.value.cause is not None
    assert os.listdir(tmp_path / "keep") == []


def test_save_dir_that_is_a_file_or_relative_cannot_be_created(tmp_path, settings_dir):
    (tmp_path / "file").write_bytes(b"x")
    for target in (tmp_path / "file", Path("relative/dir")):
        with pytest.raises(st.SaveError) as caught:
            st.save(make(target), None, settings_dir)
        assert caught.value.key == "error.cannot_create_save_dir"
    assert (tmp_path / "file").read_bytes() == b"x"


def test_step_3_failure_rolls_back_and_writes_nothing(tmp_path, settings_dir, monkeypatch):
    def probe(folder):
        raise PermissionError(13, "read only")

    monkeypatch.setattr(st, "_probe_writable", probe)
    with pytest.raises(st.SaveError) as caught:
        st.save(make(tmp_path / "a" / "b"), None, settings_dir)
    assert caught.value.key == "error.save_dir_not_writable"
    assert not (tmp_path / "a").exists() and os.listdir(settings_dir) == []


def test_step_4_failure_rolls_back_and_keeps_old_settings(tmp_path, settings_dir, monkeypatch):
    old = st.save(make(tmp_path / "old"), None, settings_dir)
    before = (settings_dir / "settings.json").read_bytes()

    def replace(source, target):
        raise PermissionError(13, "locked")

    monkeypatch.setattr(st.os, "replace", replace)
    with pytest.raises(st.SaveError) as caught:
        st.save(make(tmp_path / "new"), old, settings_dir)
    assert caught.value.key == "error.cannot_write_settings"
    assert not (tmp_path / "new").exists()
    assert os.listdir(settings_dir) == ["settings.json"] and (settings_dir / "settings.json").read_bytes() == before


def test_rollback_never_removes_the_settings_folder(tmp_path, monkeypatch):
    folder = tmp_path / "cfg"

    def probe(path):
        raise PermissionError(13, "read only")

    monkeypatch.setattr(st, "_probe_writable", probe)
    with pytest.raises(st.SaveError):
        st.save(make(folder), None, folder)
    assert folder.is_dir()


def test_leftover_probe_file_is_not_overwritten(tmp_path, settings_dir):
    (tmp_path / "s").mkdir()
    (tmp_path / "s" / ".~evidencemaker-write-test").write_bytes(b"left")
    st.save(make(tmp_path / "s"), None, settings_dir)
    assert os.listdir(tmp_path / "s") == [".~evidencemaker-write-test"]
    assert (tmp_path / "s" / ".~evidencemaker-write-test").read_bytes() == b"left"


def test_current_project_cleared_when_not_under_the_new_save_dir(tmp_path, settings_dir):
    old = make(tmp_path / "old", current_project="p")
    (tmp_path / "old" / "p").mkdir(parents=True)
    assert st.save(old, old, settings_dir).current_project == "p"
    moved = make(tmp_path / "new", current_project="p")
    assert st.save(moved, old, settings_dir).current_project is None
    (tmp_path / "third" / "p").mkdir(parents=True)
    assert st.save(make(tmp_path / "third", current_project="p"), old, settings_dir).current_project == "p"


def test_current_project_kept_when_save_dir_is_unchanged(tmp_path, settings_dir):
    old = make(tmp_path / "s", current_project="gone")
    assert st.save(old, old, settings_dir).current_project == "gone"  # FR-038 reports it at Start


@pytest.mark.parametrize("name", [None, "..", ".", "a/b", ""])
def test_project_path_only_resolves_direct_children(tmp_path, name):
    assert make(tmp_path, current_project=name).project_path() is None


def test_project_path_resolves_against_save_dir(tmp_path):
    assert make(tmp_path, current_project="p").project_path() == tmp_path / "p"


def test_a_key_of_the_other_os_survives_a_rewrite(settings_dir, log):
    (settings_dir / "settings.json").write_text(json.dumps(VALID), encoding="utf-8")
    loaded = st.load(settings_dir, "mac", log)
    assert loaded.capture_key is None
    st.write(loaded, settings_dir)
    assert st.load(settings_dir, "win", log).capture_key == KEY
