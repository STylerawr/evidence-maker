import subprocess
import sys

import pytest

from evidencemaker.core import imagemeta


@pytest.mark.parametrize("name, time", [
    ("0001_130612.png", "13:06:12"), ("0100_000000.PNG", "00:00:00"), ("9999_235959.Png", "23:59:59"),
    ("0001_240000.png", ""), ("0001_126000.png", ""), ("0001_120060.png", ""), ("001_130612.png", ""),
    ("0001_13061.png", ""), ("screenshot.png", ""), ("0001_130612 (1).png", ""),
])
def test_parse_name_gives_capture_time(name, time):
    assert imagemeta.parse_name(name) == time


def test_file_name():
    from datetime import datetime

    assert imagemeta.file_name(1, datetime(2026, 1, 1, 13, 6, 12)) == "0001_130612.png"


def test_list_pngs_in_name_order_any_case(tmp_path):
    for name in ["b.PNG", "0002_000000.png", "0001_000000.Png", "x.pdf", ".~x.pdf.tmp"]:
        (tmp_path / name).write_bytes(b"x")
    (tmp_path / "dir.png").mkdir()
    assert [p.name for p in imagemeta.list_pngs(tmp_path)] == ["0001_000000.Png", "0002_000000.png", "b.PNG"]


@pytest.mark.parametrize("scale", [1.0, 1.25, 1.5, 1.75, 2.0, 2.25])
def test_scale_round_trip_and_pixels_unchanged(tmp_path, scale):
    from PIL import Image

    image = Image.effect_noise((32, 24), 50).convert("RGB")
    path = tmp_path / "a.png"
    path.write_bytes(imagemeta.encode_png(image, scale))
    assert imagemeta.read_scale(path) == scale
    with Image.open(path) as saved:
        assert saved.tobytes() == image.tobytes()
        assert round(saved.info["dpi"][0]) == round(96 * scale)


def test_missing_phys_means_scale_one(tmp_path, png_factory):
    assert imagemeta.read_scale(png_factory(tmp_path / "a.png")) == 1.0


def test_names_and_listing_do_not_load_pillow(tmp_path):
    code = ("import sys\nfrom evidencemaker.core import imagemeta\n"
            f"imagemeta.list_pngs({str(tmp_path)!r}); imagemeta.parse_name('0001_000000.png')\n"
            "sys.exit('PIL' in sys.modules)")
    assert subprocess.run([sys.executable, "-c", code]).returncode == 0
