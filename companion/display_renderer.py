"""Render the firmware drawing commands into the native 240 × 240 RGB framebuffer."""

from functools import lru_cache

from PIL import Image, ImageDraw, ImageFont

from firmware.main import COLORS, Console, draw_screen


@lru_cache(maxsize=64)
def font(size, bold=False, mono=False):
    paths = (
        ("consolab.ttf" if bold else "consola.ttf", "DejaVuSansMono.ttf")
        if mono
        else ("segoeuib.ttf" if bold else "segoeui.ttf", "DejaVuSans.ttf")
    )
    for face in paths:
        try:
            return ImageFont.truetype(face, size)
        except OSError:
            pass
    return ImageFont.load_default(size=size)


class PillowBuffer:
    def __init__(self):
        self.image = Image.new("RGB", (240, 240))
        self.draw = ImageDraw.Draw(self.image)

    def fill(self, col):
        self.draw.rectangle((0, 0, 239, 239), fill=col)

    def hline(self, x, y, w, col):
        self.draw.line((x, y, x + w - 1, y), fill=col)

    def pixel(self, x, y, col):
        self.draw.point((x, y), fill=col)

    def text(self, value, x, y, col):
        # Keep MicroPython's eight-pixel cells even with a TrueType rasterizer.
        for i, char in enumerate(value):
            self.draw.text(
                (x + 8 * i, y), char, font=font(11, True, True), fill=col, anchor="lt"
            )

    def line(self, x1, y1, x2, y2, col):
        self.draw.line((x1, y1, x2, y2), fill=col)

    def rect(self, x, y, w, h, col):
        self.draw.rectangle((x, y, x + w - 1, y + h - 1), outline=col)

    def fill_rect(self, x, y, w, h, col):
        self.draw.rectangle((x, y, x + w - 1, y + h - 1), fill=col)


def render(state: Console) -> Image.Image:
    buffer = PillowBuffer()
    factor = (100, 72, 46)[state.brightness]
    palette = [tuple(c * factor // 100 for c in rgb) for rgb in COLORS]
    draw_screen(buffer, state, palette)
    return buffer.image
