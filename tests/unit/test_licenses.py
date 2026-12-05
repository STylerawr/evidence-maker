import re
from importlib import metadata
from pathlib import Path

import pytest

from evidencemaker.core import licenses

ROOT = Path(__file__).resolve().parents[2]
SECTIONS = licenses.parse((ROOT / "THIRD_PARTY_LICENSES.md").read_text(encoding="utf-8"))


def normal(name: str) -> str:
    return re.sub(r"[-_.]+", "-", name).lower()


def runtime_dependencies() -> list[str]:
    text = (ROOT / "pyproject.toml").read_text(encoding="utf-8")  # tomllib needs 3.11
    block = re.search(r"^dependencies = \[(.*?)^\]", text, re.S | re.M).group(1)
    return [re.match(r'\s*"([A-Za-z0-9_.-]+)', line).group(1) for line in block.splitlines()
            if line.strip().startswith('"')]


def test_own_license_comes_first():
    own = SECTIONS[0]
    assert (own.name, own.license) == ("EvidenceMaker", "MIT")
    assert own.copyright == "Copyright (c) 2026 STylerawr" and own.text.startswith("MIT License")
    version = re.search(r'^version = "(.+)"', (ROOT / "pyproject.toml").read_text(encoding="utf-8"), re.M)
    assert own.version == version.group(1)


def test_every_runtime_dependency_has_a_section():
    assert len(runtime_dependencies()) >= 8
    listed = {normal(s.name) for s in SECTIONS}
    assert [n for n in runtime_dependencies() if normal(n) not in listed] == []


def test_every_section_is_complete():
    for section in SECTIONS:
        assert section.version and section.copyright and section.license and len(section.text) > 200, section.name


def test_parser_splits_headings_from_bodies():
    parsed = licenses.parse(
        "# Title\n\nintro\n\n## a-b 1.0 (Mac)\n\n- Copyright: C\n- License: MIT\n- Note: n\n\n"
        "````text\n## not a heading\n```\ninner\n```\n````\n\n## c 2\n\n- Copyright: D\n- License: BSD\n\n"
        "````text\nx\n````\n")
    assert [(s.name, s.version, s.copyright, s.license, s.note) for s in parsed] == [
        ("a-b", "1.0 (Mac)", "C", "MIT", "n"), ("c", "2", "D", "BSD", "")]
    assert parsed[0].text == "## not a heading\n```\ninner\n```"


def test_the_bundled_file_is_found():
    assert licenses.find() == ROOT / "THIRD_PARTY_LICENSES.md"


_COPYLEFT = re.compile(r"\b[AL]?GPL|GNU (Lesser |Library |Affero )?General Public", re.I)


@pytest.mark.parametrize("distribution", sorted(metadata.distributions(), key=lambda d: d.metadata["Name"]),
                         ids=lambda d: d.metadata["Name"])
def test_no_installed_distribution_is_copyleft(distribution):
    info = distribution.metadata
    declared = [info.get("License-Expression") or ""]
    declared += [c for c in info.get_all("Classifier") or [] if c.startswith("License ::")]
    # A License field holding a whole text can mention other licences; its title is what declares this one.
    declared.append((info.get("License") or "").strip().split("\n")[0])
    assert not [d for d in declared if _COPYLEFT.search(d)]
