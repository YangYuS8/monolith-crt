"""Orthographic instrument faceplate, hit testing, and Tk event loop.

The front plane uses 10 px/mm. Top-deck depth projects right/up so both tactile
surfaces and the active display remain visible. Dimensions follow src/params.py.
"""

import math
import queue
import time
from functools import lru_cache

from PIL import Image, ImageDraw, ImageFilter, ImageFont

from .actions import ActionEngine
from .config import parse_hotkey
from .display_renderer import font, render

SIZE = (1200, 936)
X, Y, SCALE = 86, 215, 10
CRT = (X + 638 - 139, Y + 280 - 139)
AMBER, CYAN, RED = "#ffb000", "#4ce0ff", "#ff5835"
PAPER, INK = "#e7e5df", "#222626"
CONTROL_BOXES = {
    "os_link": (444, 35, 756, 83),
    "toggle_mute": (559, 120, 727, 207),
    "key1": (779, 155, 889, 200),
    "key2": (899, 155, 1009, 200),
    "wheel_press": (969, 405, 1050, 585),
}


def label(d, xy, value, size, color, bold=False, mono=False, anchor="lt"):
    d.text(xy, value, font=font(size, bold, mono), fill=color, anchor=anchor)


def screw(d, x, y, r=8):
    d.ellipse((x - r, y - r, x + r, y + r), fill="#262a2b", outline="#8c8d84", width=2)
    d.line((x - r // 2, y + r // 2, x + r // 2, y - r // 2), fill="#101316", width=3)


def key(d, cx, dotted):
    d.rounded_rectangle(
        (cx - 54, 157, cx + 54, 200), radius=9, fill="#4f514c", outline="#a3a399"
    )
    d.rounded_rectangle((cx - 48, 159, cx + 48, 195), radius=7, fill="#171c1d")
    d.rounded_rectangle(
        (cx - 47, 155, cx + 47, 188), radius=7, fill="#383f3e", outline="#535958"
    )
    if dotted:
        for x in range(cx - 32, cx + 37, 13):
            for y in (163, 173, 183):
                d.ellipse((x - 2, y - 2, x + 2, y + 1), fill="#151a1b")
                d.point((x, y + 2), fill="#83877e")
    else:
        for y in range(161, 186, 5):
            d.line((cx - 37, y, cx + 37, y), fill="#676c63", width=2)
            d.line((cx - 37, y + 2, cx + 37, y + 2), fill="#232929", width=2)


@lru_cache(maxsize=1)
def chassis():
    image = Image.new("RGB", SIZE, PAPER)
    d = ImageDraw.Draw(image)
    label(d, (55, 27), "Monolith CRT", 42, INK, True)
    label(d, (57, 83), "DESKTOP TELEMETRY COMPANION", 15, "#626962", mono=True)
    label(d, (1146, 39), "LAYOUT   2A", 22, INK, True, True, "rt")
    label(
        d, (1146, 79), "ESP32-S3   /   USB CDC", 14, "#626962", mono=True, anchor="rt"
    )
    d.line((55, 111, 1145, 111), fill="#a9afa7")

    shadow = Image.new("L", SIZE)
    sd = ImageDraw.Draw(shadow)
    sd.rounded_rectangle((103, 736, 1062, 787), radius=30, fill=110)
    image.paste("#393b35", (0, 0, *SIZE), shadow.filter(ImageFilter.GaussianBlur(15)))
    # Front shell, right side wall and sloping top deck.
    d.polygon([(1040, 218), (1114, 148), (1114, 700), (1039, 772)], fill="#797c73")
    for i in range(4):
        x, y = 1067 + i * 10, 338 - i * 10
        d.rounded_rectangle((x, y, x + 5, y + 140), radius=2, fill="#444a45")
    d.polygon([(88, 218), (155, 148), (1112, 148), (1044, 219)], fill="#b9bab0")
    d.polygon([(88, 218), (155, 148), (573, 148), (506, 219)], fill="#464e4d")
    d.line((156, 149, 1109, 149), fill="#d9dbcd", width=2)
    d.rounded_rectangle(
        (X, Y, X + 960, Y + 560), radius=23, fill="#cecec2", outline="#83897e", width=2
    )
    d.rounded_rectangle(
        (X, Y, X + 430, Y + 560), radius=23, fill="#232b2d", outline="#626c68", width=3
    )
    d.rectangle((X + 404, Y + 2, X + 420, Y + 558), fill="#252d2f")
    d.line((X + 420, Y + 1, X + 420, Y + 559), fill="#0b1112", width=4)
    d.line((X + 424, Y + 1, X + 424, Y + 558), fill="#f1eee3", width=2)
    # Inner shadow frame and smoked inspection window.
    d.rounded_rectangle(
        (107, 238, 483, 749), radius=17, fill="#151c1e", outline="#4b5552", width=2
    )
    for i in range(130):
        col = (23 + i // 20, 31 + i // 20, 32 + i // 20)
        d.line((114, 306 + i, 475, 264 + i), fill=col)
    label(d, (131, 269), "MONOLITH", 24, "#c3cdc1", True, True)
    label(d, (132, 300), "PROCESSOR MODULE", 13, "#8b9990", mono=True)
    # 34 x 26 mm board centered at X20 Z28, USB socket to the left.
    bx, by = X + 30, Y + 150
    d.rounded_rectangle(
        (bx, by, bx + 340, by + 260),
        radius=12,
        fill="#192323",
        outline="#726e51",
        width=2,
    )
    for side in (by + 14, by + 246):
        for x in range(bx + 17, bx + 335, 25):
            d.rounded_rectangle(
                (x - 5, side - 5, x + 5, side + 5), radius=2, fill="#99875a"
            )
            d.ellipse((x - 2, side - 2, x + 2, side + 2), fill="#2a302c")
    for i in range(9):
        x, y = bx + 28 + i * 9, by + 39 + i * 7
        d.line(
            [(x, by + 22), (x, y), (bx + 124, y + 22), (bx + 145, y + 22)],
            fill="#5e5940",
            width=2,
        )
    for i in range(6):
        y = by + 166 + i * 11
        d.line(
            [(bx + 182, y), (bx + 248, y), (bx + 267, y - 17), (bx + 313, y - 17)],
            fill="#494b37",
            width=2,
        )
    d.rounded_rectangle(
        (bx + 94, by + 41, bx + 274, by + 221),
        radius=9,
        fill="#454c48",
        outline="#8d9180",
        width=2,
    )
    d.rounded_rectangle(
        (bx + 103, by + 50, bx + 264, by + 212), radius=6, outline="#5a6159"
    )
    label(d, (bx + 110, by + 100), "ESP32", 36, "#c0c3ad", True, True)
    label(d, (bx + 112, by + 151), "S3  /  MCU", 14, "#a5af9e", mono=True)
    d.rounded_rectangle(
        (bx - 11, by + 99, bx + 39, by + 163),
        radius=6,
        fill="#696e66",
        outline="#999b89",
    )
    d.rounded_rectangle((bx - 8, by + 109, bx + 4, by + 153), radius=4, fill="#1e2625")
    for x in range(bx + 285, bx + 315, 10):
        for y in range(by + 45, by + 112, 14):
            d.rectangle((x, y, x + 5, y + 8), fill="#8d8468")
    label(d, (132, 697), "WS2812B", 13, "#acb3a6", mono=True)
    label(d, (132, 721), "STATUS LAMP", 11, "#7f9086", mono=True)
    # 39 x 42 mm hood, 27.72 mm square active glass.
    cx, cy = CRT[0] + 139, CRT[1] + 139
    for inset, col in (
        (0, "#989c90"),
        (2, "#f1efe3"),
        (9, "#e2e1d5"),
        (15, "#d4d4c7"),
        (23, "#8b9085"),
        (30, "#5d645d"),
        (37, "#303835"),
        (44, "#191f20"),
    ):
        d.rounded_rectangle(
            (cx - 195 + inset, cy - 210 + inset, cx + 195 - inset, cy + 210 - inset),
            radius=max(4, 29 - inset // 2),
            fill=col,
        )
    label(d, (cx - 138, cy + 154), "ST7789", 12, "#aab2a6", mono=True)
    label(d, (cx + 138, cy + 154), "240  ×  240", 12, "#aab2a6", mono=True, anchor="rt")
    label(d, (535, 244), "MONOLITH   /   2A", 16, "#555e55", True, True)
    label(d, (537, 731), "DUAL CHANNEL MONITOR", 14, "#575f57", mono=True)
    screw(d, 1017, 246)
    screw(d, 1017, 742)
    d.rounded_rectangle((969, 400, 1043, 590), radius=14, fill="#72786d")
    d.rounded_rectangle((975, 407, 1038, 584), radius=12, fill="#222929")
    d.rounded_rectangle((977, 416, 1036, 577), radius=10, fill="#676c67")
    for y in range(420, 575, 7):
        v = int(82 + 62 * math.sin(math.pi * (y - 416) / 161))
        d.line((980, y, 1034, y), fill=(v, v + 3, v), width=3)
        d.line((981, y + 3, 1033, y + 3), fill="#393e3b", width=2)
    label(d, (1008, 613), "EC11", 13, "#636c62", mono=True, anchor="mt")
    key(d, 839, False)
    key(d, 959, True)
    d.line((55, 821, 1145, 821), fill="#a9afa7")
    return image


def control_legend(d, actions):
    rows = [
        ("Safety guard", "Engage mute"),
        ("Hold trace", "Long press resets gain"),
        ("Timebase", "Long press dims CRT"),
        ("Gain", "Enter changes page"),
    ]
    if actions and actions.enabled:
        bindings = actions.config.bindings

        def title(key):
            return bindings[key].removeprefix("hotkey:").replace("_", " ").capitalize()

        rows = [
            ("Safety guard", title("toggle_mute")),
            (title("key1_short"), "Hold · " + title("key1_long")),
            (title("key2_short"), "Hold · " + title("key2_long")),
            (title("wheel_delta"), "Enter · " + title("wheel_press")),
        ]
    for (x, keycap), (name, secondary) in zip(
        ((56, "SPACE"), (338, "1"), (618, "2"), (915, "↑ ↓")), rows
    ):
        d.rounded_rectangle((x, 845, x + 56, 871), radius=4, outline="#949c93")
        label(d, (x + 28, 851), keycap, 14, INK, True, True, "mt")
        width = (1145 - x - 68) if x == 915 else 202
        for text, y, size, bold in ((name, 846, 18, True), (secondary, 877, 14, False)):
            while size > 10 and d.textlength(text, font=font(size, bold)) > width:
                size -= 1
            label(d, (x + 68, y), text, size, INK if bold else "#59635c", bold)


@lru_cache(maxsize=1)
def link_font():
    try:
        return ImageFont.truetype("msyh.ttc", 19)
    except OSError:
        return None


def faceplate(state, guard=None, actions=None):
    image = chassis().copy()
    d = ImageDraw.Draw(image)
    control_legend(d, actions)
    enabled = actions and actions.enabled
    badge = actions.badge if actions else "OS: OFF"
    d.rounded_rectangle(CONTROL_BOXES["os_link"], radius=24, outline="#879088", width=2)
    d.ellipse((461, 53, 473, 65), fill="#277257" if enabled else "#838a82")
    if link_font():
        d.text((486, 59), "OS 联动", font=link_font(), fill=INK, anchor="lm")
    else:
        label(d, (486, 59), "OS link", 19, INK, anchor="lm")
    label(d, (733, 59), badge, 18, INK, True, True, "rm")
    guard = float(state.muted) if guard is None else guard
    lamp = RED if state.muted else (AMBER if state.page == 0 else CYAN)
    # Localized LED diffusion behind the smoked polycarbonate.
    x, y = 363, 419
    radius = 55 + int(state.data["cpu"] * 0.3)
    halo = Image.new("L", (radius * 2, radius * 2))
    hd = ImageDraw.Draw(halo)
    for r in range(radius, 0, -2):
        alpha = int(105 * (1 - r / radius) ** 2)
        hd.ellipse((radius - r, radius - r, radius + r, radius + r), fill=alpha)
    image.paste(lamp, (x - radius, y - radius, x + radius, y + radius), halo)
    d.ellipse((x - 4, y - 4, x + 4, y + 4), fill=lamp)
    d.ellipse((433, 704, 449, 720), fill=lamp)
    # The guard pivots around the left hinge; its switch is visible when raised.
    d.rounded_rectangle(
        (610, 158, 708, 196), radius=6, fill="#666d65", outline="#a0a598"
    )
    d.ellipse((645, 164, 673, 186), fill="#282e2e", outline="#a1a79c", width=3)
    tipx, tipy = 675 - 27 * guard, 162 - 16 * guard
    d.line((659, 175, tipx, tipy), fill="#373e3b", width=12)
    d.line((659, 172, tipx, tipy - 1), fill="#d2d4c7", width=6)
    theta = guard * math.radians(113)
    endx, endy = 608 + 115 * math.cos(theta), 166 - 53 * math.sin(theta)
    roof = [(607, 162), (624, 148), (endx + 16, endy - 13), (endx, endy + 1)]
    d.polygon(
        [(607, 162), (endx, endy + 1), (endx, endy + 20), (607, 182)], fill="#a93e18"
    )
    d.polygon(roof, fill="#ff7c36", outline="#f8995f")
    d.line((611, 173, endx, endy + 11), fill="#df5721", width=4)
    screw(d, 609, 177, 6)
    image.paste(render(state).resize((277, 277), Image.Resampling.NEAREST), CRT)
    return image


class Simulator:
    def __init__(self, root, state, sampler, bridge=None, actions=None):
        import tkinter as tk

        from PIL import ImageTk

        self.photo_type = ImageTk.PhotoImage
        self.actions = actions or ActionEngine()
        self.sent_keys = {}
        self.root, self.state, self.sampler, self.bridge = root, state, sampler, bridge
        self.guard = 0.0
        self.pressed = None
        self.last_sample = self.last_paint = 0.0
        self.dirty = True
        self.scale, self.offset = 1, (0, 0)
        self.keyboard_down = set()
        self.had_link = False
        root.title("Monolith CRT  /  Layout 2A")
        h = min(790, root.winfo_screenheight() - 100)
        root.geometry("%dx%d" % (h * 1200 // 936, h))
        self.canvas = tk.Canvas(root, bg=PAPER, highlightthickness=0)
        self.canvas.pack(fill="both", expand=True)
        self.picture = self.canvas.create_image(0, 0, anchor="nw")
        self.canvas.bind("<Configure>", self.invalidate)
        self.canvas.bind("<ButtonPress-1>", self.press)
        self.canvas.bind("<ButtonRelease-1>", self.release)
        self.canvas.bind("<Button-2>", lambda _: self.action("wheel_press"))
        self.canvas.bind(
            "<MouseWheel>",
            lambda e: self.action("wheel_delta", 1 if e.delta > 0 else -1),
        )
        root.bind("<KeyPress>", self.keypress)
        root.bind("<KeyRelease>", lambda e: self.keyboard_down.discard(e.keycode))
        root.bind("<FocusOut>", lambda _: self.keyboard_down.clear())
        self.tick()

    def invalidate(self, _):
        self.dirty = True

    def action(self, name, value=1, *, physical=False):
        if name == "os_link":
            self.actions.enabled = not self.actions.enabled
            self.last_sample = 0.0
            self.actions.last_guard = None
            self.actions.error = None
            if self.actions.enabled and self.state.muted:
                self.actions.dispatch(
                    self.state, "toggle_mute", self.state.switch, physical=True
                )
        else:
            binding = self.actions.config.bindings[name]
            if (
                self.actions.enabled
                and not self.state.muted
                and binding.startswith("hotkey:")
                and self.root.focus_displayof() is not None
            ):
                # Several USB events can arrive before Tk processes the injected keypresses.
                vk = parse_hotkey(binding.removeprefix("hotkey:"))[-1]
                deadline, pending = self.sent_keys.get(vk, (0, 0))
                now = time.monotonic()
                self.sent_keys[vk] = (now + 0.5, pending + 1 if now < deadline else 1)
            self.actions.dispatch(self.state, name, value, physical=physical)
        self.dirty = True

    def keypress(self, e):
        deadline, pending = self.sent_keys.get(e.keycode, (0, 0))
        if pending and deadline > time.monotonic():
            self.sent_keys[e.keycode] = (deadline, pending - 1)
            return
        key = e.keysym
        if e.keycode in self.keyboard_down and key not in ("Up", "Down"):
            return
        self.keyboard_down.add(e.keycode)
        if key in ("space", "Return", "Up", "Down"):
            action = {
                "space": "toggle_mute",
                "Return": "wheel_press",
                "Up": "wheel_delta",
                "Down": "wheel_delta",
            }
            self.action(action[key], -1 if key == "Down" else 1)
        elif key in ("1", "2", "exclam", "at", "quotedbl") or e.keycode in (49, 50):
            n = 1 if key in ("1", "exclam") or e.keycode == 49 else 2
            self.action("key%d_%s" % (n, "long" if e.state & 1 else "short"))

    def hit(self, e):
        x, y = (
            (e.x - self.offset[0]) / self.scale,
            (e.y - self.offset[1]) / self.scale,
        )
        return next(
            (
                key
                for key, (a, b, c, d) in CONTROL_BOXES.items()
                if a <= x <= c and b <= y <= d
            ),
            None,
        )

    def press(self, e):
        self.pressed = (self.hit(e), time.monotonic())

    def release(self, e):
        if self.pressed:
            key, start = self.pressed
            self.pressed = None
            if key and self.hit(e) == key:
                if key in ("key1", "key2"):
                    key += "_long" if time.monotonic() - start >= 0.65 else "_short"
                self.action(key)

    def tick(self):
        now = time.monotonic()
        if self.bridge:
            linked = self.bridge.connected.is_set()
            if self.had_link and not linked:
                self.state.switch = False
                self.actions.last_guard = None
                self.dirty = True
            self.had_link = linked
            while True:
                try:
                    event = self.bridge.events.get_nowait()
                except queue.Empty:
                    break
                self.action(event["name"], event["value"], physical=True)
        if now - self.last_sample >= 0.125:
            f = self.sampler.sample()
            if self.bridge:
                f["mute_req"] = self.state.remote_mute
                f["os_mask"] = self.actions.os_mask
                self.bridge.publish(f)
                self.state.link = "USB" if self.bridge.connected.is_set() else "WAIT"
            else:
                self.state.link = "DEMO" if self.sampler.demo else "HOST"
            self.state.sample(f)
            self.last_sample = now
            self.dirty = True
        change = max(-0.16, min(0.16, float(self.state.muted) - self.guard))
        self.guard += change
        if self.dirty or change:
            self.paint()
            if self.last_paint:
                self.state.fps = round(1 / max(0.001, now - self.last_paint))
            self.last_paint = now
            self.dirty = False
        self.root.after(20, self.tick)

    def paint(self):
        w, h = self.canvas.winfo_width(), self.canvas.winfo_height()
        if min(w, h) < 2:
            return
        self.scale = min(w / SIZE[0], h / SIZE[1])
        size = tuple(max(1, round(n * self.scale)) for n in SIZE)
        self.offset = ((w - size[0]) // 2, (h - size[1]) // 2)
        image = faceplate(self.state, self.guard, self.actions).resize(
            size, Image.Resampling.LANCZOS
        )
        self.photo = self.photo_type(image)
        self.canvas.coords(self.picture, *self.offset)
        self.canvas.itemconfigure(self.picture, image=self.photo)
