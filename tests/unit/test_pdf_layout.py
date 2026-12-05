import pytest

from evidencemaker.core import pdf_layout as pl


@pytest.mark.parametrize("per_page, paper, width, height, slot", [
    (1, (297, 210), 267, 150.2, 174.0),
    (2, (210, 297), 189, 106.3, 130.5),
    (3, (297, 420), 190, 106.9, 128.0),
])
def test_check_values_of_the_contract(per_page, paper, width, height, slot):
    layout = pl.layout(per_page)
    assert (layout.page_width, layout.page_height) == paper
    assert layout.slot_height == pytest.approx(slot)
    rect = pl.place(layout, 0, 1920, 1080, 1.0)
    assert (round(rect.width, 1), round(rect.height, 1)) == (width, height)


@pytest.mark.parametrize("per_page", [1, 2, 3])
def test_images_are_centred_in_their_slot_area(per_page):
    layout = pl.layout(per_page)
    for index in range(per_page):
        rect = pl.place(layout, index, 800, 600, 1.0)
        area = layout.image_area(index)
        assert rect.x + rect.width / 2 == pytest.approx(layout.page_width / 2)
        assert rect.y + rect.height / 2 == pytest.approx(area.y + area.height / 2)
        assert area.y == pytest.approx(10 + 8 + index * layout.slot_height + 6)
    assert layout.slot_top(per_page - 1) + layout.slot_height == pytest.approx(layout.page_height - 18)


def test_scale_is_uniform_and_measured_by_apparent_size():
    layout = pl.layout(2)
    k = 189 / 1920
    small = pl.place(layout, 0, 640, 480, 1.0)
    assert small.width == pytest.approx(640 * k) and small.height == pytest.approx(480 * k)  # never enlarged
    scaled = pl.place(layout, 0, 1280, 960, 2.0)  # 200 % display: same apparent size, same drawn size
    assert (scaled.width, scaled.height) == (pytest.approx(small.width), pytest.approx(small.height))


@pytest.mark.parametrize("size", [(3840, 1080), (1000, 4000)])
def test_oversized_images_shrink_into_the_area_keeping_their_aspect(size):
    layout = pl.layout(2)
    rect = pl.place(layout, 0, *size, 1.0)
    area = layout.image_area(0)
    assert rect.width <= area.width + 1e-9 and rect.height <= area.height + 1e-9
    assert rect.width / rect.height == pytest.approx(size[0] / size[1])
    assert rect.width == pytest.approx(area.width) or rect.height == pytest.approx(area.height)


@pytest.mark.parametrize("count, per_page, pages", [(100, 1, 100), (100, 2, 50), (100, 3, 34), (1, 3, 1), (4, 3, 2)])
def test_page_count(count, per_page, pages):
    assert pl.page_count(count, per_page) == pages


def test_last_page_keeps_the_slot_positions():
    layout = pl.layout(3)
    assert pl.slot_of(3, 3) == (1, 0)
    assert pl.slot_of(0, 3) == (0, 0) and pl.slot_of(2, 3) == (0, 2)
    assert layout.slot_top(0) == pytest.approx(18)


@pytest.mark.parametrize("number, time, caption, bookmark", [
    (1, "13:06:13", "Step 1　13:06:13", "Step 1  13:06:13"),
    (12, "", "Step 12", "Step 12"),
])
def test_step_texts(number, time, caption, bookmark):
    assert (pl.caption(number, time), pl.bookmark(number, time)) == (caption, bookmark)
