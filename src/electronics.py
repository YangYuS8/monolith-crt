"""Assembled reference solids with material tags for the studio. Units are mm."""

from geometry import box, cylinder, dshaft, slab
from params import (
    ACTIVE,
    DECK_Y,
    ENC_BUSH_D,
    ENC_D,
    ENC_H,
    ENC_W,
    ENC_X,
    ESP_H,
    ESP_W,
    ESP_X,
    ESP_Y,
    ESP_Z,
    GLASS,
    GLASS_T,
    H,
    KEY_PLATE_Z,
    KEY_X,
    LED_X,
    LED_Y,
    LED_Z,
    PCB_T,
    PITCH,
    REFS,
    SHIELD,
    SHIELD_T,
    STEM_D,
    SW_BODY,
    TACT_H,
    TACT_W,
    TFT_FIX_D,
    TFT_H,
    TFT_HOLES,
    TFT_W,
    TFT_X,
    TFT_Y,
    TFT_Z,
    TOGGLE_PLATE_D,
    TOGGLE_PLATE_W,
    TOGGLE_X,
    USB_Y,
    WALL,
    WHEEL_T,
    WHEEL_X,
    WHEEL_Y,
    WHEEL_Z,
)
from build123d import Cylinder, Pos, Rot
from build123d import Compound


def esp():
    x, y, z = ESP_X, ESP_Y, ESP_Z
    a = [
        ("pcb", box(x, y, z, ESP_W, PCB_T, ESP_H)),
        (
            "shield",
            box(x + 1.7, y - PCB_T / 2 - SHIELD_T / 2, z, SHIELD, SHIELD_T, SHIELD),
        ),
    ]
    # USB socket shell opens out through the left cheek.
    left = x - ESP_W / 2
    plug = box(left + 1.5, USB_Y, z, 6.5, 3.2, 8.8) - box(
        left + 0.8, USB_Y, z, 7, 2.2, 7.4
    )
    a.extend([("steel", plug), ("dark", box(left + 0.2, USB_Y, z, 3.8, 0.55, 6.25))])
    for sign in (-1, 1):
        for i in range(12):
            px = x + (i - 5.5) * PITCH
            pz = z + sign * (ESP_H / 2 - 1.35)
            a.extend(
                [
                    ("gold", cylinder(px, y - 0.86, pz, 1.48, 0.16, "Y")),
                    ("gold", box(px, y - 0.9, pz, 0.52, 4.4, 0.52)),
                ]
            )
    for i in range(4):
        a.append(("ic", box(x - 11.7, y - 1.35, z + (i - 1.5) * 4.8, 3.15, 1, 2.7)))
        for j in range(4):
            for sign in (-1, 1):
                a.append(
                    (
                        "tin",
                        box(
                            x - 11.7 + sign * 1.73,
                            y - 1.14,
                            z + (i - 1.5) * 4.8 + (j - 1.5) * 0.55,
                            0.42,
                            0.62,
                            0.26,
                        ),
                    )
                )
    for i in range(10):
        for j in (-1, 1):
            px = x + (i - 4.5) * 2.4
            pz = z + j * 9.9
            a.append(("ceramic", box(px, y - 1.08, pz, 1.35, 0.55, 0.64)))
            for dx in (-0.55, 0.55):
                a.append(("tin", box(px + dx, y - 1.12, pz, 0.25, 0.6, 0.64)))
    return a


def tft():
    x, y, z = TFT_X, TFT_Y, TFT_Z
    pcb = box(x, y, z, TFT_W, PCB_T, TFT_H)
    for px, pz in TFT_HOLES:
        pcb = pcb - cylinder(px, y, pz, TFT_FIX_D, 3, "Y")
    glass_y = y - PCB_T / 2 - GLASS_T / 2
    a = [
        ("pcb", pcb),
        ("glass", box(x, glass_y, z, GLASS, GLASS_T, GLASS)),
        ("screen", box(x, glass_y - GLASS_T / 2 - 0.025, z, ACTIVE, 0.05, ACTIVE)),
    ]
    for i in range(8):
        a.append(
            (
                "gold",
                box(x + (i - 3.5) * PITCH, y + 2.8, z - TFT_H / 2 + 2, 0.55, 4.4, 0.55),
            )
        )
    return a


def encoder():
    x, y, z = ENC_X, WHEEL_Y, WHEEL_Z
    face = x + ENC_W / 2
    return [
        ("steel", box(x, y, z, ENC_W, ENC_D, ENC_H)),
        ("dark", box(x - ENC_W / 2 - 0.65, y, z, 1.3, ENC_D - 0.5, ENC_H - 0.5)),
        ("tin", box(face + 0.35, y, z, 0.7, ENC_D + 1.2, ENC_H + 0.5)),
        ("steel", cylinder(face + 1.6, y, z, ENC_BUSH_D, 2.3, "X")),
        (
            "steel",
            dshaft(
                (face + 2.75 + WHEEL_X + WHEEL_T / 2 - 0.45) / 2,
                y,
                z,
                WHEEL_X + WHEEL_T / 2 - 0.45 - face - 2.75,
            ),
        ),
    ]


def toggle():
    x, y = TOGGLE_X, DECK_Y
    underside = H - WALL
    a = [
        ("dark", box(x, y, underside - SW_BODY[2] / 2, *SW_BODY)),
        ("steel", cylinder(x, y, H - 1, 6, 3.7)),
        ("steel", slab(x, y, H + 0.48, TOGGLE_PLATE_W, TOGGLE_PLATE_D, 1.8, 1)),
        ("steel", cylinder(x, y, H + 1.75, 6.8, 0.8)),
        ("steel", Pos(x, y, H + 5.0) * Rot(0, -13, 0) * Cylinder(1.04, 6.7)),
    ]
    for i in (-1, 0, 1):
        a.append(
            ("tin", box(x + i * 3.3, y, underside - SW_BODY[2] - 1.6, 1.7, 0.6, 3.2))
        )
    return a


def tact():
    x = sum(KEY_X) / 2
    a = [("pcb", box(x, DECK_Y, KEY_PLATE_Z, KEY_X[1] - KEY_X[0] + TACT_W + 2, 8, 1.6))]
    floor = KEY_PLATE_Z + 0.8
    for px in KEY_X:
        a.extend(
            [
                ("dark", box(px, DECK_Y, floor + 1.55, TACT_W, TACT_W, 3.1)),
                ("tin", box(px, DECK_Y, floor + 3.25, TACT_W - 0.2, TACT_W - 0.2, 0.3)),
                (
                    "ic",
                    cylinder(
                        px, DECK_Y, floor + (3.4 + TACT_H) / 2, STEM_D, TACT_H - 3.4
                    ),
                ),
            ]
        )
    return a


def lights():
    return [
        ("pcb", box(LED_X, LED_Y, LED_Z, 9, 1.6, 8)),
        ("ivory", box(LED_X, LED_Y - 1.45, LED_Z, 5, 1.3, 5)),
        ("amber", cylinder(LED_X, LED_Y - 2.15, LED_Z, 3.3, 0.2, "Y")),
    ]


def groups():
    return dict(zip(REFS, (esp(), tft(), encoder(), toggle(), tact(), lights())))


def compounds(groups):
    return {
        name: Compound(children=[shape for _, shape in components])
        for name, components in groups.items()
    }
