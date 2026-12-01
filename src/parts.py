"""Seven printable solids; geometry stays in assembly coordinates for STEP and motion."""

from math import cos, pi, sin
from geometry import box, cylinder, dshaft, outline, slab, xz_profile
from params import (
    ACTIVE,
    BACK,
    BOSS_D,
    BOSS_X,
    BOSS_Z,
    CLEARANCE,
    CORNER,
    D,
    DECK_DEPTH,
    DECK_RADIUS,
    DECK_Y,
    DOT_D,
    DOT_X,
    DOT_Y,
    ENC_BUSH_D,
    ENC_D,
    ENC_H,
    ENC_TRAVEL,
    ENC_W,
    ENC_X,
    ESP_H,
    ESP_Y,
    ESP_Z,
    FOOT_D,
    FOOT_DEPTH,
    FOOT_X,
    FOOT_Y,
    GUARD_ANGLE,
    GUARD_L,
    GUARD_ROOF,
    GUARD_T,
    GUARD_W,
    H,
    HEAD_D,
    HINGE_D,
    HINGE_X,
    HINGE_Z,
    HOOD_DEPTH,
    HOOD_H,
    HOOD_R,
    HOOD_W,
    INSERT_D,
    INSERT_L,
    KEY_CORNER,
    KEY_D,
    KEY_GUIDE_RADIUS,
    KEY_PLATE_Z,
    KEY_RISE,
    KEY_SKIRT_RADIUS,
    KEY_W,
    KEY_X,
    LIP,
    LIP_LENGTH,
    LIP_W,
    LIP_Y,
    PCB_T,
    PRINTED,
    RAIL_T,
    RIDGE_PITCH,
    RIDGE_W,
    SCREW_D,
    SEAM,
    SKIRT,
    STEM_D,
    TACT_H,
    TACT_W,
    TEETH,
    TFT_BOSS_D,
    TFT_HOLES,
    TFT_PEG_D,
    TFT_W,
    TFT_X,
    TFT_Y,
    TFT_Z,
    TOGGLE_HOLE,
    TOGGLE_POCKET_D,
    TOGGLE_POCKET_DEPTH,
    TOGGLE_POCKET_W,
    TOGGLE_X,
    TOOTH_DEPTH,
    USB_H,
    USB_STEP_DEPTH,
    USB_STEP_MARGIN,
    USB_W,
    USB_Y,
    USB_Z,
    VENT_COUNT,
    VENT_H,
    VENT_PITCH,
    VENT_START,
    VENT_W,
    W,
    WALL,
    WHEEL_D,
    WHEEL_T,
    WHEEL_X,
    WHEEL_Y,
    WHEEL_Z,
)
from build123d import Cone, Polygon, Pos, RectangleRounded, Rot, extrude, loft


def foot_rails(gap=0):
    return [
        box(
            x,
            (FOOT_Y[0] - 5 + D) / 2,
            RAIL_T / 2,
            10 + 2 * gap,
            D - FOOT_Y[0] + 5 + 2 * gap,
            RAIL_T + 2 * gap,
        )
        for x in FOOT_X
    ]


def seam_tabs(gap=0):
    x = SEAM + LIP / 2 - 0.1
    return [
        box(
            x, WALL * 0.55, H / 2, LIP + 0.4 + 2 * gap, LIP_W + 2 * gap, H - 9 + 2 * gap
        ),
        *[
            box(x, LIP_Y, z, LIP + 0.4 + 2 * gap, LIP_LENGTH + 2 * gap, LIP_W + 2 * gap)
            for z in (WALL * 0.56, H - WALL * 0.56)
        ],
    ]


def housing(left):
    end = D - BACK - CLEARANCE
    outer = outline(0, D)
    cavity = loft(
        [
            xz_profile(W / 2, y, H / 2, W - 2 * WALL, H - 2 * WALL, CORNER)
            for y in (WALL, D + 1)
        ],
        ruled=True,
    )
    body = (outer - cavity) & box(W / 2, end / 2, H / 2, W + 2, end, H + 2)
    lo, hi = (0, SEAM) if left else (SEAM, W)
    body = body & box((lo + hi) / 2, D / 2, H / 2, hi - lo, D + 2, H + 2)
    for x in BOSS_X[:1] if left else BOSS_X[1:]:
        for z in BOSS_Z:
            boss = cylinder(x, end - 5, z, BOSS_D, 10, "Y")
            body = body + boss
            body = body - cylinder(
                x, end - INSERT_L / 2, z, INSERT_D, INSERT_L + 1, "Y"
            )
    for rail in foot_rails(CLEARANCE):
        body = body - rail
    return body


def left_shell():
    s = housing(True)
    for tab in seam_tabs():
        s = s + tab
    s = s - box(0, USB_Y, USB_Z, 8, USB_H, USB_W)
    s = s - box(
        0,
        USB_Y,
        USB_Z,
        2 * USB_STEP_DEPTH,
        USB_H + 2 * USB_STEP_MARGIN,
        USB_W + 2 * USB_STEP_MARGIN,
    )
    for i in range(VENT_COUNT):
        s = s - box(
            WALL / 2, VENT_START + i * VENT_PITCH, H * 0.56, WALL + 2, VENT_W, VENT_H
        )
    # Upper/lower PCB edge guides. The open rear accepts the populated board.
    for sign in (-1, 1):
        z = ESP_Z + sign * (ESP_H / 2 + CLEARANCE + 1)
        s = s + box(5, ESP_Y, z, 7, 4, 2)
        s = s + box(5, ESP_Y - PCB_T / 2 - CLEARANCE - 0.6, z - sign, 7, 1.2, 2)
    return s


def screen_profile(y, w, h, r):
    return xz_profile(TFT_X, y, TFT_Z, w, h, r, True)


def hinge_lugs():
    lugs = []
    for side in (-1, 1):
        y = DECK_Y + side * (GUARD_W / 2 + 1.1)
        lug = box(HINGE_X, y, H + 1.2, 4, 1.45, 3.4) + cylinder(
            HINGE_X, y, HINGE_Z, 4, 1.45, "Y"
        )
        lugs.append(lug - cylinder(HINGE_X, y, HINGE_Z, HINGE_D + 0.25, 2, "Y"))
    return lugs


def right_shell():
    s = housing(False)
    for groove in seam_tabs(CLEARANCE):
        s = s - groove
    bezel = loft(
        [
            screen_profile(y, w, h, r)
            for y, w, h, r in (
                (-HOOD_DEPTH, HOOD_W - 1.6, HOOD_H - 1.6, HOOD_R - 0.6),
                (-HOOD_DEPTH + 0.65, HOOD_W, HOOD_H, HOOD_R),
                (0.5, HOOD_W + 1, HOOD_H + 1, HOOD_R + 1),
            )
        ],
        ruled=True,
    )
    aperture = loft(
        [
            screen_profile(y, w, h, r)
            for y, w, h, r in (
                (-HOOD_DEPTH - 1, HOOD_W - 3.2, HOOD_H - 3.2, 2.8),
                (-HOOD_DEPTH + 0.45, HOOD_W - 4, HOOD_H - 4, 2.5),
                (WALL + 0.25, ACTIVE + 0.8, ACTIVE + 0.8, 1),
            )
        ],
        ruled=True,
    )
    s = (s + bezel) - aperture
    for x, z in TFT_HOLES:
        length = TFT_Y - PCB_T / 2 - WALL + 0.15
        s = s + cylinder(x, WALL - 0.15 + length / 2, z, TFT_BOSS_D, length, "Y")
        s = s - cylinder(x, WALL + length / 2, z, TFT_PEG_D, length + 0.2, "Y")
    for sign in (-1, 1):
        for dz in (-12, 12):
            s = s + box(
                TFT_X + sign * (TFT_W / 2 + CLEARANCE + 0.65),
                3.8,
                TFT_Z + dz,
                1.3,
                4,
                6,
            )
    # Recess spans the front and exposes the wheel through the right cheek.
    wheel_cut = loft(
        [
            xz_profile(
                WHEEL_X - 0.2, y, WHEEL_Z, WHEEL_T + 1.45, WHEEL_D + 3, 1.4, True
            )
            for y in (-1, WHEEL_Y + 2)
        ],
        ruled=True,
    )
    s = s - wheel_cut
    s = s - box(W - 1, WHEEL_Y + 3, WHEEL_Z, 4, 11, WHEEL_D - 6)
    # Anti-rotation saddle behind the screen; throat leaves axial push travel.
    ex = ENC_X
    ey = WHEEL_Y
    for sign in (-1, 1):
        z = WHEEL_Z + sign * (ENC_H / 2 + CLEARANCE + 0.85)
        s = s + box(
            (ex + W - WALL) / 2, ey + ENC_D / 2 - 1, z, W - WALL - ex + 1, 3, 1.7
        )
    s = s - box(ex, 2.1, WHEEL_Z, ENC_W + 3, 2.5, ENC_H + 2)
    for z in (
        WHEEL_Z - ENC_H / 2 - CLEARANCE - 0.85,
        WHEEL_Z + ENC_H / 2 + CLEARANCE + 0.85,
    ):
        s = s - box(WHEEL_X, ey + 3, z, WHEEL_T + 2 * CLEARANCE + ENC_TRAVEL, 20, 2)
        s = s + box(ex, ey + ENC_D, z, 3, ENC_D + 2, 1.7)
        s = s + box((ex + W - 1) / 2, ey + ENC_D * 1.25, z, W - 1 - ex + 1, 2.5, 1.7)
    # Switch PCB rests on two side ledges, open towards the back.
    for sign in (-1, 1):
        x = (sum(KEY_X) / 2) + sign * (
            (KEY_X[1] - KEY_X[0] + TACT_W + 2) / 2 + CLEARANCE + 0.85
        )
        s = s + box(x, DECK_Y, H - 5.4, 1.7, 8, 9)
        s = s + box(x - sign * 0.8, DECK_Y, KEY_PLATE_Z - 1.3, 3, 8, 1)
        s = s + box(x, DECK_Y + 5, H - 5, 1.7, 4, 9)
    for lug in hinge_lugs():
        s = s + lug
    s = s - cylinder(TOGGLE_X, DECK_Y, H, TOGGLE_HOLE, 10)
    s = s - slab(
        TOGGLE_X, DECK_Y, H, TOGGLE_POCKET_W, TOGGLE_POCKET_D, 2 * TOGGLE_POCKET_DEPTH
    )
    mid = sum(KEY_X) / 2
    deck_w = KEY_X[1] - KEY_X[0] + KEY_W + 2.4
    deck = loft(
        [
            Pos(mid, DECK_Y, z) * RectangleRounded(w, d, DECK_RADIUS)
            for z, w, d in (
                (H - DECK_DEPTH, deck_w - 0.7, KEY_D + 1.5),
                (H + 0.1, deck_w + 0.8, KEY_D + 3),
            )
        ],
        ruled=True,
    )
    s = s - deck
    for x in KEY_X:
        s = s - slab(
            x,
            DECK_Y,
            H - 1,
            KEY_W + 2 * CLEARANCE,
            KEY_D + 2 * CLEARANCE,
            5,
            KEY_GUIDE_RADIUS,
        )
        s = s - slab(
            x,
            DECK_Y,
            H - WALL - 1.25,
            KEY_W + 2 * (SKIRT + CLEARANCE),
            KEY_D + 2 * (SKIRT + CLEARANCE),
            2.5,
            KEY_SKIRT_RADIUS,
        )
    s = s - cylinder(
        WHEEL_X - ENC_TRAVEL / 2,
        WHEEL_Y,
        WHEEL_Z,
        WHEEL_D + 2 * CLEARANCE,
        WHEEL_T + ENC_TRAVEL + 2 * CLEARANCE,
        "X",
    )
    return s


def back_plate():
    s = outline(0, D) & box(W / 2, D - BACK / 2, H / 2, W + 1, BACK, H + 1)
    for rail in foot_rails():
        s = s + rail
    for x in FOOT_X:
        for y in FOOT_Y:
            s = s - cylinder(x, y, 0, FOOT_D, 2 * FOOT_DEPTH)
    for x in BOSS_X:
        for z in BOSS_Z:
            sink = (
                Pos(x, D - 0.5, z) * Rot(-90, 0, 0) * Cone(SCREW_D / 2, HEAD_D / 2, 1)
            )
            s = s - cylinder(x, D - BACK / 2, z, SCREW_D, BACK + 2, "Y") - sink
    return s


def wheel():
    # Continuous alternating-radius cross section gives one closed toothed rim.
    pts = []
    for i in range(TEETH):
        for off, depth in ((0, TOOTH_DEPTH), (0.28, 0), (0.60, 0), (0.88, TOOTH_DEPTH)):
            a = 2 * pi * (i + off) / TEETH
            pts.append(((WHEEL_D / 2 - depth) * cos(a), (WHEEL_D / 2 - depth) * sin(a)))
    section = Polygon(*pts, align=None)
    rim = (
        Pos(WHEEL_X - WHEEL_T / 2, WHEEL_Y, WHEEL_Z)
        * Rot(0, 90, 0)
        * extrude(section, amount=WHEEL_T)
    )
    relief = cylinder(
        WHEEL_X - WHEEL_T / 2,
        WHEEL_Y,
        WHEEL_Z,
        ENC_BUSH_D + 2 * CLEARANCE,
        2 * (ENC_TRAVEL + CLEARANCE),
        "X",
    )
    return rim - dshaft(WHEEL_X, WHEEL_Y, WHEEL_Z, WHEEL_T + 2, CLEARANCE) - relief


def guard():
    # The two moving ears straddle the switch; pivot along Y for a left-opening lid.
    t = GUARD_T
    lid = slab(GUARD_L / 2, 0, GUARD_ROOF, GUARD_L, GUARD_W, t, 0.8)
    for sign in (-1, 1):
        y = sign * (GUARD_W - t) / 2
        prof = Polygon(
            (-1, 0),
            (1.2, -1),
            (GUARD_L, GUARD_ROOF - 2.3),
            (GUARD_L, GUARD_ROOF + 0.2),
            (0, GUARD_ROOF + 0.2),
            (-1.6, 2),
            align=None,
        )
        side = Pos(0, y + t / 2, 0) * Rot(90, 0, 0) * extrude(prof, amount=t)
        lid = lid + side + cylinder(0, y, 0, 4, t, "Y")
    lid = lid + slab(GUARD_L - 0.7, 0, GUARD_ROOF - 0.85, 1.4, GUARD_W, 2.35, 0.4)
    lid = lid - cylinder(0, 0, 0, HINGE_D + 0.35, GUARD_W + 1, "Y")
    return Pos(HINGE_X, DECK_Y, HINGE_Z) * Rot(0, GUARD_ANGLE, 0) * lid


def key(x, dotted):
    skirt_z = H - WALL - CLEARANCE - 0.5
    base = slab(
        x, DECK_Y, skirt_z, KEY_W + 2 * SKIRT, KEY_D + 2 * SKIRT, 1, KEY_SKIRT_RADIUS
    )
    top = H + KEY_RISE - 0.32
    cap = slab(x, DECK_Y, (skirt_z + top) / 2, KEY_W, KEY_D, top - skirt_z, KEY_CORNER)
    s = base + cap
    stem_top = KEY_PLATE_Z + 0.8 + TACT_H
    s = s - cylinder(
        x,
        DECK_Y,
        (skirt_z - 0.51 + stem_top) / 2,
        STEM_D + 2 * CLEARANCE,
        stem_top - skirt_z + 0.53,
    )
    if dotted:
        for i in range(-2, 3):
            for j in range(-2, 3):
                s = s + cylinder(
                    x + i * DOT_X, DECK_Y + j * DOT_Y, top + 0.13, DOT_D, 0.38
                )
    else:
        for j in range(-3, 4):
            s = s + slab(
                x,
                DECK_Y + j * RIDGE_PITCH,
                top + 0.13,
                KEY_W - 1.4,
                RIDGE_W,
                0.38,
                0.18,
            )
    return s


def make_parts():
    return dict(
        zip(
            PRINTED,
            (
                left_shell(),
                right_shell(),
                back_plate(),
                wheel(),
                guard(),
                key(KEY_X[0], False),
                key(KEY_X[1], True),
            ),
        )
    )
