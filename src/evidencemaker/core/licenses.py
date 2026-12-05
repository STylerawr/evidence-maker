"""Read THIRD_PARTY_LICENSES.md, the single source of the About screen (research R14, FR-082)."""

import sys
from dataclasses import dataclass
from pathlib import Path

_FILE = "THIRD_PARTY_LICENSES.md"


@dataclass
class Section:
    name: str
    version: str
    copyright: str = ""
    license: str = ""
    note: str = ""
    text: str = ""


def parse(markdown: str) -> list[Section]:
    """One ``## <name> <version>`` section per package; the licence text sits in a four-backtick block."""
    sections: list[Section] = []
    block: list[str] | None = None
    for line in markdown.splitlines():
        if block is not None:
            if line.startswith("````"):
                if sections:
                    sections[-1].text += ("\n\n" if sections[-1].text else "") + "\n".join(block).strip("\n")
                block = None
            else:
                block.append(line)
        elif line.startswith("````"):
            block = []
        elif line.startswith("## "):
            name, _, version = line[3:].strip().partition(" ")
            sections.append(Section(name, version))
        elif sections:
            for key, attribute in (("- Copyright:", "copyright"), ("- License:", "license"), ("- Note:", "note")):
                if line.startswith(key):
                    setattr(sections[-1], attribute, line[len(key):].strip())
    return sections


def find() -> Path | None:
    """The file in a source checkout, or the copy installed by ``pip install .``."""
    candidates = (Path(__file__).resolve().parents[3] / _FILE, Path(sys.prefix) / "share" / "evidencemaker" / _FILE)
    return next((path for path in candidates if path.is_file()), None)
