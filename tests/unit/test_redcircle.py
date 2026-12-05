import pytest
from PIL import Image

from evidencemaker.core.redcircle import draw_red_circle

RED = (255, 0, 0)
WHITE = (255, 255, 255)


def draw(scale, center=(150, 120), size=(300, 240), mode="RGB"):
    image = Image.new(mode, size, "white")
    draw_red_circle(image, center, scale)
    return image


def changed_box(image):
    from PIL import ImageChops

    return ImageChops.difference(image.convert("RGB"), Image.new("RGB", image.size, WHITE)).getbbox()


@pytest.mark.parametrize("scale, diameter, width", [(1.0, 50, 3), (1.5, 75, 4), (2.0, 100, 6), (0.2, 10, 1)])
def test_size_and_width_follow_the_display_scale(scale, diameter, width):
    image = draw(scale)
    left, top, right, bottom = changed_box(image)
    assert abs((right - left) - diameter) <= 1 and abs((bottom - top) - diameter) <= 1
    assert abs((left + right) / 2 - 150) <= 1 and abs((top + bottom) / 2 - 120) <= 1
    assert image.getpixel((150, 120)) == WHITE  # a ring, not a disc
    ring = [x for x in range(left, 150) if image.getpixel((x, 120))[1] < 128]
    assert abs(len(ring) - width) <= 1
    if width >= 3:
        assert image.getpixel((ring[len(ring) // 2], 120)) == RED


def test_only_the_circle_changes():
    image = draw(1.0)
    box = changed_box(image)
    assert box[0] >= 124 and box[1] >= 94 and box[2] <= 176 and box[3] <= 146


def test_edge_is_smooth():
    colours = {c for _, c in draw(1.0).getcolors(100000)}
    assert RED in colours and any(c not in (RED, WHITE) and c[0] == 255 for c in colours)


@pytest.mark.parametrize("center", [None, (-1, 10), (10, -1), (300, 10), (10, 240)])
def test_a_center_outside_the_image_draws_nothing(center):
    assert changed_box(draw(1.0, center=center)) is None


@pytest.mark.parametrize("center", [(0, 0), (299, 239)])
def test_a_circle_at_the_border_is_clipped(center):
    image = draw(1.0, center=center)
    assert image.size == (300, 240) and changed_box(image) is not None


def test_rgba_images_stay_opaque():
    image = draw(1.0, mode="RGBA")
    assert image.mode == "RGBA" and image.getchannel("A").getextrema() == (255, 255)
