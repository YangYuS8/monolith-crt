"""Standalone Monolith CRT 2A bench diagnostic. Run directly on the ESP32-S3."""

import json
import sys
import time

try:
    from machine import Pin, SPI, disable_irq, enable_irq
    import framebuf
    import neopixel
except ImportError:
    Pin = None

if hasattr(time, "ticks_ms"):
    ticks_ms, ticks_diff, sleep_ms = time.ticks_ms, time.ticks_diff, time.sleep_ms
else:

    def ticks_ms():
        return int(time.monotonic() * 1000)

    def ticks_diff(now, previous):
        return now - previous

    def sleep_ms(ms):
        time.sleep(ms / 1000)


PINS = dict(
    sck=12, mosi=11, dc=9, cs=10, rst=8, a=4, b=5, sw=6, mute=7, k1=13, k2=14, led=15
)


def pin(name, mode=None, **kwargs):
    return Pin(PINS[name], Pin.OUT if mode is None else mode, **kwargs)


class Display:
    """4 线 SPI，内置 ST7789 驱动。240×240 RGB565 显存按 30 行窗口分片写入。"""

    STRIP = 240 * 30 * 2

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
        self.view = memoryview(self.data)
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
        for y in range(0, 240, 30):
            self.command(0x2B, bytes((0, y, 0, y + 29)))
            offset = y * 240 * 2
            self.command(0x2C, self.view[offset : offset + self.STRIP])


LIMIT = 256


class USBInput:
    def __init__(self, stream):
        import select

        self.stream = stream
        self.poll = select.poll()
        self.poll.register(stream, select.POLLIN)

    def read(self):
        # REPL stdin is a character stream. Never wait for the rest of a line.
        chunk = bytearray()
        try:
            while len(chunk) < LIMIT and self.poll.poll(0):
                char = self.stream.read(1)
                if not char:
                    break
                chunk.extend(char.encode() if isinstance(char, str) else char)
        except OSError:
            pass  # Keep polling controls and servicing the watchdog.
        return chunk


# RGB565 framebuffer words are little-endian in memory; ST7789 expects MSB first.
def rgb565(r, g, b):
    word = ((r & 248) << 8) | ((g & 252) << 3) | (b >> 3)
    return ((word & 255) << 8) | (word >> 8)


BARS = tuple(
    rgb565(*rgb)
    for rgb in (
        (255, 0, 0),
        (0, 255, 0),
        (0, 0, 255),
        (0, 255, 255),
        (255, 0, 255),
        (255, 255, 0),
    )
)
SWEEP = ((32, 0, 0), (0, 32, 0), (0, 0, 32), (32, 12, 0), (0, 20, 20), (0, 0, 0))
WHITE = 0xFFFF
SWITCHES = ("mute", "k1", "k2", "sw")
NAMES = ("MTS-102", "KEY1", "KEY2", "EC11 SW")


def calibration(fb):
    fb.fill(0)
    fb.rect(0, 0, 240, 240, WHITE)
    fb.text("TL", 3, 3, WHITE)
    fb.text("BR", 221, 228, WHITE)
    fb.text("ST7789  /  240x240", 44, 8, WHITE)
    for i, color in enumerate(BARS):
        x = 6 + i * 38
        fb.fill_rect(x, 25, 38, 19, color)
        fb.text("RGBCMY"[i], x + 15, 47, WHITE)
    for i, (tag, colors) in enumerate(
        (("RGB", BARS[:3]), ("BGR", (BARS[2], BARS[1], BARS[0])))
    ):
        x = 12 + 118 * i
        fb.text(tag, x, 65, WHITE)
        for j, color in enumerate(colors):
            fb.fill_rect(x + 32 + j * 17, 62, 16, 14, color)


def sweep_step(led, index):
    led[0] = SWEEP[index]
    led.write()
    return (index + 1) % len(SWEEP)


class Matrix:
    transitions = (0, -1, 1, 0, 1, 0, 0, -1, -1, 0, 0, 1, 0, 1, -1, 0)

    def __init__(self, pins):
        self.pins = pins
        self.level = {k: p.value() for k, p in pins.items()}
        self.count = {k: 0 for k in pins}
        self.ab = self.level["a"] * 2 + self.level["b"]
        self.edges = self.detents = self.direction = 0

    def rotary(self, _):
        a, b = self.pins["a"].value(), self.pins["b"].value()
        new = 2 * a + b
        self.count["a"] += a != self.level["a"]
        self.count["b"] += b != self.level["b"]
        self.level["a"], self.level["b"] = a, b
        self.edges += self.transitions[self.ab * 4 + new]
        self.ab = new
        if abs(self.edges) == 4:
            self.direction = 1 if self.edges > 0 else -1
            self.detents += self.direction
            self.edges = 0

    def poll(self):
        for k in SWITCHES:
            value = self.pins[k].value()
            if self.level[k] != value:
                self.level[k] = value
                self.count[k] += 1

    def snapshot(self):
        token = disable_irq() if Pin is not None else None
        try:
            a = self.level["a"]
            b = self.level["b"]
            a_edges = self.count["a"]
            b_edges = self.count["b"]
            detents = self.detents
            direction = self.direction
        finally:
            if Pin is not None:
                enable_irq(token)
        # Only rotary() runs in the IRQ. Switch readings belong to the polling loop.
        level = {k: self.level[k] for k in SWITCHES}
        count = {k: self.count[k] for k in SWITCHES}
        level["a"], level["b"] = a, b
        count["a"], count["b"] = a_edges, b_edges
        return {
            "v": 1,
            "type": "diag",
            "level": level,
            "count": count,
            "detents": detents,
            "direction": "CW +" if direction > 0 else "CCW -" if direction < 0 else "--",
        }


def draw_matrix(fb, row):
    fb.fill_rect(2, 84, 236, 140, 0)
    fb.text("INPUT     GPIO  RAW  EDGES", 7, 85, WHITE)
    for i, (key, name) in enumerate(
        zip(SWITCHES + ("a", "b"), NAMES + ("EC11 A", "EC11 B"))
    ):
        text = "%-9s  %2d    %d   %d" % (
            name,
            PINS[key],
            row["level"][key],
            row["count"][key],
        )
        fb.text(text, 7, 103 + 16 * i, WHITE)
    fb.text("DETENT %d  %s" % (row["detents"], row["direction"]), 7, 208, BARS[3])


class PingReader:
    def __init__(self):
        self.line = bytearray()
        self.overflow = False

    def feed(self, chunk, send):
        for byte in chunk:
            if byte == 10:
                if not self.overflow and self.line:
                    try:
                        msg = json.loads(bytes(self.line).decode())
                        if (
                            isinstance(msg, dict)
                            and type(msg.get("v")) is int
                            and msg["v"] == 1
                            and msg.get("type") == "ping"
                        ):
                            send('{"v":1,"type":"pong","pins_ok":true}\n')
                    except (ValueError, RuntimeError):
                        pass
                self.line = bytearray()
                self.overflow = False
            elif len(self.line) == LIMIT - 1:
                self.overflow = True
            else:
                self.line.append(byte)


def run():
    try:
        from micropython import kbd_intr
    except ImportError:
        return _run_device()
    try:
        kbd_intr(-1)
        return _run_device()
    finally:
        kbd_intr(3)


def _run_device():
    screen = Display()
    calibration(screen.fb)
    pins = {k: pin(k, Pin.IN, pull=Pin.PULL_UP) for k in SWITCHES + ("a", "b")}
    matrix = Matrix(pins)
    for k in ("a", "b"):
        pins[k].irq(handler=matrix.rotary, trigger=Pin.IRQ_RISING | Pin.IRQ_FALLING)
    led = neopixel.NeoPixel(pin("led"), 1)
    reader, usb = PingReader(), USBInput(sys.stdin)
    last_draw = last_led = last_report = last_row = None
    index = 0
    try:
        while True:
            now = ticks_ms()
            matrix.poll()
            reader.feed(usb.read(), sys.stdout.write)
            if last_led is None or ticks_diff(now, last_led) >= 500:
                index = sweep_step(led, index)
                last_led = now
            if last_draw is None or ticks_diff(now, last_draw) >= 200:
                row = matrix.snapshot()
                draw_matrix(screen.fb, row)
                screen.show()
                if row != last_row or ticks_diff(now, last_report) >= 1000:
                    print(json.dumps(row, separators=(",", ":")))
                    last_report, last_row = now, row
                last_draw = now
            sleep_ms(2)
    finally:
        for k in ("a", "b"):
            pins[k].irq(handler=None)
        sweep_step(led, len(SWEEP) - 1)


if __name__ == "__main__":
    if Pin is None:
        lines = []
        PingReader().feed(b'{"v":1,"type":"ping"}\n', lines.append)
        assert json.loads(lines[0])["pins_ok"] and len(set(PINS.values())) == len(PINS)
        sys.stdout.write(lines[0])
    else:
        run()
