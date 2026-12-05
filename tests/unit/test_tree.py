import pytest

from evidencemaker.core import tree


@pytest.fixture
def save(tmp_path):
    root = tmp_path / "save"
    layout = {
        "b_project/130000": ["0001_130000.png", "0002_130001.PNG", "memo.txt", "130000.pdf"],
        "b_project/090000": ["0001_090000.png", "a.PDF", "b.pdf", ".~090000.x.pdf.tmp"],
        "a_project/100000": [],
    }
    for folder, files in layout.items():
        (root / folder).mkdir(parents=True)
        for name in files:
            (root / folder / name).write_bytes(b"not an image")
    (root / "c_empty").mkdir()
    (root / "loose.png").write_bytes(b"")
    (root / "b_project" / "loose.png").write_bytes(b"")
    (root / "b_project" / "130000" / "dir.png").mkdir()
    return root


def test_tree_is_ordered_and_counted_from_names_only(save):
    result = tree.build(save)
    assert not result.missing_save_dir
    assert [p.name for p in result.projects] == ["a_project", "b_project", "c_empty"]
    project = result.projects[1]
    assert (project.kind, project.shots, project.pdf_count, project.path) == ("project", 3, None, save / "b_project")
    assert [(s.kind, s.name, s.shots, s.pdf_count) for s in project.children] == [
        ("session", "090000", 1, 2), ("session", "130000", 2, 1)]
    assert result.projects[0].shots == 0 and result.projects[2].children == []
    assert project.created is not None and not project.is_current and not project.is_capturing


@pytest.mark.parametrize("count, mark", [(None, ""), (0, ""), (1, "✓"), (2, "✓2"), (11, "✓11")])
def test_pdf_mark(count, mark):
    assert tree.pdf_mark(count) == mark


@pytest.mark.parametrize("path", [None, "gone", "file"])
def test_missing_save_dir(tmp_path, path):
    (tmp_path / "file").write_bytes(b"")
    result = tree.build(None if path is None else tmp_path / path)
    assert result.missing_save_dir and result.projects == []


def test_a_folder_vanishing_during_the_scan_is_left_out(save, monkeypatch):
    original = tree._folders

    def folders(path):
        found = original(path)
        if path == save:
            import shutil

            shutil.rmtree(save / "a_project")
        return found

    monkeypatch.setattr(tree, "_folders", folders)
    assert [p.name for p in tree.build(save).projects] == ["b_project", "c_empty"]


def test_marks(save):
    result = tree.build(save)
    tree.mark(result, "b_project", save / "b_project" / "130000")
    a, b, _ = result.projects
    assert (b.is_current, a.is_current) == (True, False)
    assert [s.is_capturing for s in b.children] == [False, True] and not b.is_capturing
    assert not any(s.is_current for s in b.children)
    tree.mark(result, None, None)
    assert not b.is_current and not b.children[1].is_capturing


ACTIONS = ("capture_into", "export", "rename", "open_folder")


@pytest.mark.parametrize("action", ACTIONS)
def test_a_vanished_folder_is_reported_before_every_other_rule(save, action):
    gone = save / "gone"
    assert tree.check_action(action, gone, gone, busy=True) == "error.folder_not_found"


@pytest.mark.parametrize("action", ACTIONS + ("refresh",))
def test_everything_waits_while_a_dialog_or_export_is_open(save, action):
    assert tree.check_action(action, save / "a_project", None, busy=True) == "error.unavailable_busy"


@pytest.mark.parametrize("action, target, expected", [
    ("capture_into", "a_project", "error.unavailable_capturing"),
    ("export", "b_project/130000", None),  # reported in the export summary (FR-050)
    ("export", "b_project", None),
    ("rename", "b_project/130000", "error.unavailable_capturing_folder"),
    ("rename", "b_project", "error.unavailable_capturing_project"),
    ("rename", "b_project/090000", None),
    ("rename", "a_project", None),
    ("open_folder", "b_project/130000", None),
    ("refresh", None, None),
])
def test_actions_while_capturing(save, action, target, expected):
    path = None if target is None else save / target
    assert tree.check_action(action, path, save / "b_project" / "130000") == expected


@pytest.mark.parametrize("action", ACTIONS)
def test_actions_while_idle(save, action):
    assert tree.check_action(action, save / "b_project", None) is None


@pytest.mark.parametrize("source, expected", [
    ("b_project", "new"), ("a_project", "b_project"), ("b_project/130000", "b_project")])
def test_the_current_project_follows_a_rename(save, source, expected):
    assert tree.current_after_rename(save, "b_project", save / source, "new") == expected


def test_no_current_project_stays_none(save):
    assert tree.current_after_rename(save, None, save / "a_project", "new") is None
