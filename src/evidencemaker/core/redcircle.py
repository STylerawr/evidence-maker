"""The red circle of the second capture key (research R7, FR-017). Pillow is imported lazily."""

_DIAMETER = 50  # on-screen pixels at 100 %
_WIDTH = 3
_SMOOTH = 4  # supersampling factor


def draw_red_circle(image, center, scale: float) -> None:
    """Draw into ``image`` around ``center``; nothing when the center is None or outside the image."""
    from PIL import Image, ImageDraw

    if center is None or not (0 <= center[0] < image.width and 0 <= center[1] < image.height):
        return
    diameter = round(_DIAMETER * scale)
    width = max(1, round(_WIDTH * scale))
    side = diameter + 2
    left, top = round(center[0] - side / 2), round(center[1] - side / 2)
    mask = Image.new("L", (side * _SMOOTH, side * _SMOOTH), 0)
    ImageDraw.Draw(mask).ellipse(
        (_SMOOTH, _SMOOTH, (diameter + 1) * _SMOOTH - 1, (diameter + 1) * _SMOOTH - 1),
        outline=255, width=width * _SMOOTH)
    mask = mask.resize((side, side), Image.Resampling.BOX)
    red = (255, 0, 0, 255)[:len(image.getbands())]
    image.paste(red, (left, top, left + side, top + side), mask)
