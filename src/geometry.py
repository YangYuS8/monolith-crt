"""Primitives located by their assembled centre in millimetres."""

from build123d import (
    Box,
    Cylinder,
    Polygon,
    RectangleRounded,
    Pos,
    Rot,
    extrude,
    loft,
)
import params as p


def box(x, y, z, w, d, h):
    return Pos(x, y, z) * Box(w, d, h)


def cylinder(x, y, z, diam, length, axis="Z"):
    rot = {"X": Rot(0, 90, 0), "Y": Rot(-90, 0, 0), "Z": Rot()}[axis]
    return Pos(x, y, z) * rot * Cylinder(diam / 2, length)


def slab(x, y, z, w, d, h, r=0.8):
    return Pos(x, y, z - h / 2) * extrude(RectangleRounded(w, d, r), amount=h)


def xz_profile(x, y, z, w, h, corner, rounded=False):
    if rounded:
        section = RectangleRounded(w, h, corner)
    else:
        a, b, r = w / 2, h / 2, corner
        section = Polygon(
            (-a + r, -b),
            (a - r, -b),
            (a, -b + r),
            (a, b - r),
            (a - r, b),
            (-a + r, b),
            (-a, b - r),
            (-a, -b + r),
        )
    return Pos(x, y, z) * Rot(90, 0, 0) * section


def outline(y0, y1):
    stations = ((y0, p.EDGE), (y0 + p.EDGE, 0), (y1 - p.EDGE, 0), (y1, p.EDGE))
    return loft(
        [
            xz_profile(
                p.W / 2, y, p.H / 2, p.W - 2 * i, p.H - 2 * i, p.CORNER - 0.4 * i
            )
            for y, i in stations
        ],
        ruled=True,
    )


def dshaft(x, y, z, length, gap=0):
    radius = p.SHAFT_D / 2
    rod = cylinder(x, y, z, p.SHAFT_D + 2 * gap, length, "X")
    return rod - box(x, y, z + p.D_FLAT - radius + gap + 5, length + 2, 20, 10)
