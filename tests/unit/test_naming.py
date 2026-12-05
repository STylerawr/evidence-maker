from datetime import date, datetime

import pytest

from evidencemaker.core import naming


@pytest.mark.parametrize("name", ["", " ", "　", "  　 "])
def test_empty_or_blank(name):
    assert "empty_or_blank" in naming.validate_name(name)


@pytest.mark.parametrize("name", ["a\tb", "a\x00", "a\x1fb", "a\x7f"])
def test_control_char(name):
    assert "control_char" in naming.validate_name(name)


@pytest.mark.parametrize("char", list('\\/:*?"<>|'))
def test_forbidden_char(char):
    assert naming.validate_name(f"a{char}b") == ["forbidden_char"]


@pytest.mark.parametrize("name", ["a ", "a.", "a　", ".."])
def test_trailing(name):
    assert "trailing_space_or_period" in naming.validate_name(name)


@pytest.mark.parametrize("name", ["CON", "con", "Prn", "AUX", "nul", "COM1", "com9", "LPT1", "lpt9", "con.txt",
                                  "NUL.tar.gz", "AUX .x"])
def test_reserved(name):
    assert naming.validate_name(name) == ["reserved_name"]


@pytest.mark.parametrize("name", ["COM0", "COM10", "CONSOLE", "a.con", " x", "案件A", "2026-11-29_2"])
def test_valid(name):
    assert naming.validate_name(name) == []


def test_all_reasons_returned_together():
    assert set(naming.validate_name("a:\t.")) == {"control_char", "forbidden_char", "trailing_space_or_period"}
    assert set(naming.validate_name(" ")) == {"empty_or_blank", "trailing_space_or_period"}


def test_duplicate_is_case_insensitive():
    assert naming.is_duplicate("abc", ["ABC"])
    assert not naming.is_duplicate("abd", ["ABC"])


def test_rename_excludes_self_and_allows_case_only():
    assert not naming.is_duplicate("abc", ["Abc", "other"], exclude="Abc")
    assert naming.is_duplicate("abc", ["Abc", "ABC"], exclude="Abc")


def test_default_project_name():
    today = date(2026, 11, 29)
    assert naming.default_project_name(today, []) == "2026-11-29"
    assert naming.default_project_name(today, ["2026-11-29"]) == "2026-11-29_2"
    assert naming.default_project_name(today, ["2026-11-29", "2026-11-29_2"]) == "2026-11-29_3"


def test_session_folder_name():
    start = datetime(2026, 11, 29, 9, 5, 7)
    assert naming.session_folder_name(start, []) == "090507"
    assert naming.session_folder_name(start, ["090507"]) == "090507_2"


def test_next_free_name_takes_smallest_free_suffix_case_insensitively():
    assert naming.next_free_name("a", []) == "a"
    assert naming.next_free_name("a", ["A", "a_3"]) == "a_2"
    assert naming.next_free_name("s", ["S.PDF", "s_2.pdf", "s_4.pdf"], ".pdf") == "s_3.pdf"
    assert naming.next_free_name("s", ["s"], ".pdf") == "s.pdf"
