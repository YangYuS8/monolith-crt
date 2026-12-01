"""Make a square phosphor display texture with a reticle and two timing traces."""

from PIL import Image, ImageDraw, ImageFont
from params import ROOT
from pathlib import Path


def make():
    image = Image.new("RGB", (1024, 1024), (9, 15, 16))
    pen = ImageDraw.Draw(image)
    gold = (255, 184, 69)
    cyan = (92, 223, 218)
    fontfile = Path("C:/Windows/Fonts/consola.ttf")

    def label(x, y, text, size, color):
        font = (
            ImageFont.truetype(str(fontfile), size)
            if fontfile.exists()
            else ImageFont.load_default(size=size)
        )
        pen.text((x, y), text, font=font, fill=color)

    label(42, 35, "A / B    LOGIC SCOPE", 42, gold)
    label(792, 44, "TRIG  +", 33, cyan)
    pen.line((40, 111, 983, 111), fill=gold, width=3)
    for x in range(44, 983, 23):
        for y in range(148, 840, 23):
            pen.point((x, y), fill=(105, 107, 78))
    for i in range(11):
        x = 44 + 92 * i
        for y in range(150, 839, 11):
            pen.line((x, y, x, y + 5), fill=(110, 111, 78), width=3)
    for i in range(8):
        y = 150 + 92 * i
        for x in range(44, 970, 11):
            pen.line((x, y, x + 5, y), fill=(110, 111, 78), width=3)
    for y, edges, col in (
        (
            314,
            (101, 171, 213, 267, 312, 351, 392, 429, 483, 593, 673, 784, 829, 904, 941),
            gold,
        ),
        (648, (144, 225, 313, 351, 431, 493, 687, 802, 901), cyan),
    ):
        level = y + 83
        points = [(45, level)]
        for x in edges:
            points.append((x, level))
            level = 2 * y - level
            points.append((x, level))
        points.append((979, level))
        pen.line(points, fill=col, width=7)
    for y, col in ((838, gold), (850, cyan)):
        pen.line((44, y, 980, y), fill=col, width=3)
    for x, w, text, col in (
        (42, 260, "A   1.00 V", gold),
        (325, 260, "B   2.00 V", cyan),
        (608, 365, "T   250 us/div", gold),
    ):
        pen.rounded_rectangle((x, 884, x + w, 960), 7, outline=col, width=3)
        label(x + 15, 903, text, 34, col)
    image.save(ROOT / "assets/oled_ui.png")


if __name__ == "__main__":
    make()
