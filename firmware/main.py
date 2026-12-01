"""Monolith CRT 2A / MicroPython ESP32_GENERIC_S3。USB 供电，开关对地有效。"""

from machine import Pin, SPI, disable_irq, enable_irq
import framebuf
import neopixel
from time import ticks_ms, ticks_diff, sleep_ms

PINS = dict(
    sck=12, mosi=11, dc=9, cs=10, rst=8, a=4, b=5, sw=6, mute=7, k1=13, k2=14, led=15
)


def pin(name, mode=Pin.OUT, **kwargs):
    return Pin(PINS[name], mode, **kwargs)


class Display:
    """4 线 SPI，内置 ST7789 驱动。通过分行窗口写入 240×240 RGB565。"""

    def __init__(self):
        self.cs = pin("cs", value=1)
        self.dc = pin("dc", value=0)
        reset = pin("rst", value=1)
        self.spi = SPI(
            1,
            baudrate=32_000_000,
            polarity=0,
            phase=0,
            sck=pin("sck"),
            mosi=pin("mosi"),
            miso=None,
        )
        reset.off()
        sleep_ms(20)
        reset.on()
        sleep_ms(120)
        for cmd, data, delay in (
            (0x01, b"", 150),
            (0x11, b"", 120),
            (0x3A, b"\x55", 0),
            (0x36, b"\x00", 0),
            (0x21, b"", 0),
            (0x13, b"", 0),
            (0x29, b"", 20),
        ):
            self.command(cmd, data)
            sleep_ms(delay)
        self.data = bytearray(240 * 240 * 2)
        self.fb = framebuf.FrameBuffer(self.data, 240, 240, framebuf.RGB565)

    def command(self, cmd, payload=b""):
        self.cs.off()
        self.dc.off()
        self.spi.write(bytes([cmd]))
        if payload:
            self.dc.on()
            self.spi.write(payload)
        self.cs.on()

    def show(self):
        self.command(0x2A, b"\0\0\0\xef")
        self.command(0x2B, b"\0\0\0\xef")
        self.command(0x2C, self.data)


def color(r, g, b):
    word = ((r & 248) << 8) | ((g & 252) << 3) | (b >> 3)
    return ((word & 255) << 8) | (word >> 8)


GOLD, CYAN = color(247, 174, 61), color(71, 205, 209)
GRID, DARK = color(49, 58, 54), color(8, 13, 14)
display = Display()
pixel = neopixel.NeoPixel(pin("led"), 1)
keys = {
    k: pin(k, Pin.IN, pull=Pin.PULL_UP) for k in ("sw", "mute", "k1", "k2", "a", "b")
}
level, page, hold, mode, brightness = 50, 0, False, 0, 1
muted = not keys["mute"].value()
phase = 0


def light():
    pixel[0] = (
        (0, 0, 0)
        if muted
        else (
            (5 * brightness, 2 * brightness, 0)
            if page == 0
            else (0, 2 * brightness, 3 * brightness)
        )
    )
    pixel.write()


def draw():
    fb = display.fb
    fb.fill(DARK)
    fb.text("A/B  LOGIC SCOPE" if page == 0 else "MIX  /  CONTROL", 9, 10, GOLD)
    fb.text("MUTE" if muted else ("HOLD" if hold else "RUN"), 197, 10, CYAN)
    fb.hline(8, 25, 224, GOLD)
    for x in range(10, 232, 11):
        for y in range(35, 194, 5):
            fb.pixel(x, y, GRID)
    for y in range(35, 194, 22):
        fb.hline(9, y, 222, GRID)
    if page == 0:
        for baseline, period, col in (
            (77, 38 + mode * 8, GOLD),
            (153, 67 + mode * 12, CYAN),
        ):
            prev = baseline
            for x in range(10, 230):
                y = (
                    baseline
                    if muted
                    else baseline
                    + (1 if (x + phase) % period < period // 2 else -1)
                    * (6 + level // 5)
                )
                fb.line(x, prev, x, y, col)
                prev = y
    else:
        fb.text("MONITOR LEVEL", 18, 73, CYAN)
        fb.rect(18, 104, 202, 20, GRID)
        fb.fill_rect(19, 105, level * 2, 18, GOLD if not muted else GRID)
    fb.hline(8, 202, 224, CYAN)
    fb.text("VOL %02d" % level, 10, 216, GOLD)
    fb.text("TIME x%d" % (mode + 1), 98, 216, CYAN)
    fb.text("2A", 209, 216, GOLD)
    display.show()


# 同时监听 A/B；一整格累积四个有效跳变，毛刺的往返跳变会抵消。
transitions = (0, -1, 1, 0, 1, 0, 0, -1, -1, 0, 0, 1, 0, 1, -1, 0)
last_ab = (keys["a"].value() << 1) | keys["b"].value()
edges = 0


def rotary(_):
    global last_ab, edges
    current = (keys["a"].value() << 1) | keys["b"].value()
    edges += transitions[(last_ab << 2) | current]
    last_ab = current


for k in ("a", "b"):
    keys[k].irq(handler=rotary, trigger=Pin.IRQ_RISING | Pin.IRQ_FALLING)


def action(name, long_press):
    global page, hold, mode, level, brightness
    if name == "sw":
        page = 1 - page
    elif name == "k1":
        if long_press:
            level = 50
        else:
            hold = not hold
    elif name == "k2":
        if long_press:
            brightness = brightness % 3 + 1
        else:
            mode = (mode + 1) % 3


# 这里可接入 USB HID Consumer Control 或 Wi-Fi 消息。当前音量为本地参数。
# GPIO7 由硬件开关保持电平；静音期间拒绝所有调节，指示灯熄灭。
tracked = ("sw", "mute", "k1", "k2")
stable = {k: keys[k].value() for k in tracked}
raw = stable.copy()
changed = {k: ticks_ms() for k in tracked}
pressed = changed.copy()
last_draw = ticks_ms()
light()
draw()
while True:
    now = ticks_ms()
    dirty = False
    token = disable_irq()
    detents = (abs(edges) // 4) * (1 if edges >= 0 else -1)
    edges -= detents * 4
    enable_irq(token)
    if detents and not muted:
        level = max(0, min(100, level + detents * 2))
        dirty = True
    for k in tracked:
        v = keys[k].value()
        if raw[k] != v:
            raw[k], changed[k] = v, now
        if stable[k] == v or ticks_diff(now, changed[k]) < 22:
            continue
        stable[k] = v
        if k == "mute":
            muted = v == 0
            light()
        elif v == 0:
            pressed[k] = now
        elif not muted:
            action(k, ticks_diff(now, pressed[k]) >= 650)
            light()
        dirty = True
    if ticks_diff(now, last_draw) >= 100 and not hold and not muted and page == 0:
        phase = (phase + 2) % 65520
        dirty = True
    if dirty:
        draw()
        last_draw = now
    sleep_ms(2)
