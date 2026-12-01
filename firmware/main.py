"""Monolith CRT 2A. Copy this single file to the ESP32-S3 as main.py."""

import json
import math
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


# Shared with companion.protocol. Keep this section dependency-free on MicroPython.
LIMIT = 256  # Includes LF.
EVENTS = (
    "toggle_mute",
    "key1_short",
    "key1_long",
    "key2_short",
    "key2_long",
    "wheel_delta",
    "wheel_press",
)


def number(value, low, high, integer=False):
    if type(value) not in (int, float) or not math.isfinite(value):
        raise ValueError("finite number required")
    result = max(low, min(high, value))
    return int(result) if integer else round(result, 1)


def validate(obj):
    if not isinstance(obj, dict) or type(obj.get("v")) is not int or obj["v"] != 1:
        raise ValueError("unsupported version")
    if obj.get("type") == "event":
        name, value = obj.get("name"), obj.get("value")
        if name not in EVENTS or type(value) is not int:
            raise ValueError("invalid event")
        accepted = (
            (-1, 1)
            if name == "wheel_delta"
            else ((0, 1) if name == "toggle_mute" else (1,))
        )
        if value not in accepted:
            raise ValueError("invalid event value")
        return dict(v=1, type="event", name=name, value=value)
    if obj.get("type") != "telemetry":
        raise ValueError("unknown frame")
    state = obj["ai_state"]
    if state == "active":
        state = "busy"
    if state not in ("idle", "busy", "rendering"):
        raise ValueError("invalid activity")
    label = obj["ai_label"]
    if not isinstance(label, str):
        raise ValueError("invalid label")
    label = "".join(c if 32 <= ord(c) <= 126 else "?" for c in label[:10])
    if obj["mute_req"] is not None and type(obj["mute_req"]) is not bool:
        raise ValueError("invalid mute request")
    mask = obj.get("os_mask", 0)
    if type(mask) is not int or not 0 <= mask <= 127:
        raise ValueError("invalid os_mask")
    frame = dict(
        v=1,
        type="telemetry",
        seq=number(obj["seq"], 0, 2147483647, True),
        cpu=number(obj["cpu"], 0, 100),
        ram=number(obj["ram"], 0, 100),
        gpu=None if obj["gpu"] is None else number(obj["gpu"], 0, 100),
        net_rx=number(obj["net_rx"], 0, 9999999, True),
        net_tx=number(obj["net_tx"], 0, 9999999, True),
        ai_state=state,
        ai_label=label,
        mute_req=obj["mute_req"],
    )
    if "os_mask" in obj:
        frame["os_mask"] = mask
    return frame


class LineReader:
    """Bound memory and discard an entire overlong line, including its suffix."""

    def __init__(self):
        self.buffer = bytearray()
        self.skipping = False

    def feed(self, chunk):
        frames = []
        for byte in chunk:
            if byte == 10:
                if self.buffer and not self.skipping:
                    try:
                        frames.append(validate(json.loads(bytes(self.buffer).decode())))
                    except (
                        ValueError,
                        TypeError,
                        KeyError,
                        OverflowError,
                        RuntimeError,
                    ):
                        pass
                self.buffer = bytearray()
                self.skipping = False
            elif not self.skipping:
                if len(self.buffer) == LIMIT - 1:
                    self.skipping = True
                else:
                    self.buffer.append(byte)
        return frames


def demo_frame(seq):
    t = seq / 8
    return dict(
        v=1,
        type="telemetry",
        seq=seq,
        cpu=round(42 + 26 * math.sin(1.7 * t) + 12 * math.cos(4 * t), 1),
        gpu=round(51 + 35 * math.cos(t), 1),
        ram=round(58 + 6 * math.sin(t / 3), 1),
        net_rx=int(940 + 680 * math.sin(t)),
        net_tx=int(180 + 130 * math.cos(t)),
        ai_state="rendering",
        ai_label="BLENDER",
        mute_req=None,
    )


PAGES = ("SCOPE", "SYSTEM", "AI")
TIMEBASE = ("0.5x", "1x", "2x")
HISTORY = 120


class Console:
    """The same control state and rolling history drive the board and desktop."""

    def __init__(self):
        self.page = 0
        self.hold = self.switch = self.remote_mute = False
        self.level, self.mode, self.brightness = 50, 1, 0
        self.data = demo_frame(0)
        self.cpu, self.gpu = [], []
        self.low = self.high = None
        self.fps, self.link = 0, "DEMO"

    @property
    def muted(self):
        return self.switch or self.remote_mute

    def sample(self, frame):
        self.data = frame
        if self.hold or self.muted:
            return
        for trace, val in ((self.cpu, frame["cpu"]), (self.gpu, frame["gpu"])):
            if len(trace) == HISTORY:
                trace.pop(0)
            trace.append(val)
        value = frame["cpu"]
        self.low = value if self.low is None else min(value, self.low)
        self.high = value if self.high is None else max(value, self.high)

    def event(self, name, value=1):
        if name == "toggle_mute":
            self.switch = bool(value)
        elif self.muted:
            return
        elif name == "key1_short":
            self.hold = not self.hold
        elif name == "key1_long":
            self.level = 50
            self.low = self.high = None
        elif name == "key2_short":
            self.mode = (self.mode + 1) % 3
        elif name == "key2_long":
            self.brightness = (self.brightness + 1) % 3
        elif name == "wheel_press":
            self.page = (self.page + 1) % len(PAGES)
        elif name == "wheel_delta":
            self.level = max(0, min(100, self.level + 2 * value))


# Drawing primitives use the common subset of framebuf and the Pillow adapter.
COLORS = (
    (255, 176, 0),
    (76, 224, 255),
    (13, 16, 20),
    (40, 51, 54),
    (137, 154, 153),
    (237, 235, 219),
    (255, 88, 53),
    (18, 23, 28),
)


def percent(value):
    return "--" if value is None else "%d%%" % round(value)


def draw_screen(fb, s, palette):
    amber, cyan, bg, grid, grey, white, alert, scan = palette
    fb.fill(bg)
    for y in range(2, 240, 4):
        fb.hline(0, y, 240, scan)
    title = (
        "SAFE LOCK"
        if s.muted
        else ("A/B  LOGIC SCOPE", "SYSTEM MONITOR", "AGENT ACTIVITY")[s.page]
    )
    accent = alert if s.muted else amber
    fb.text(title, 10, 11, accent)
    status = "LOCK" if s.muted else ("HOLD" if s.hold and s.page == 0 else s.link)
    fb.text(status, 231 - 8 * len(status), 11, cyan if not s.muted else alert)
    fb.hline(9, 27, 222, accent)
    f = s.data
    if s.muted:
        for x in range(12, 225, 16):
            fb.line(x, 43, x + 8, 35, alert)
        fb.rect(93, 78, 54, 41, alert)
        fb.fill_rect(84, 103, 72, 43, alert)
        fb.fill_rect(118, 116, 5, 14, bg)
        fb.text("M U T E D", 84, 162, white)
        fb.text("INPUTS LOCKED", 68, 183, grey)
    elif s.page == 0:
        for y in range(39, 196, 22):
            fb.hline(10, y, 220, grid)
        for x in range(10, 232, 22):
            for y in range(39, 195, 4):
                fb.pixel(x, y, grid)
        for history, bottom, col in ((s.cpu, 111, amber), (s.gpu, 190, cyan)):
            window = (120, 60, 30)[s.mode]
            trace = history[-window:]
            prev = None
            for i, val in enumerate(trace):
                x = 230 - (len(trace) - 1 - i) * 220 // (window - 1)
                if val is None:
                    prev = None
                    continue
                y = bottom - min(65, int(val * (s.level + 10) / 100))
                if prev is None:
                    fb.pixel(x, y, col)
                else:
                    fb.line(prev[0], prev[1], x, y, col)
                prev = (x, y)
        fb.text("A " + percent(s.cpu[-1] if s.cpu else None), 13, 35, amber)
        extrema = "LO %s  HI %s" % (percent(s.low), percent(s.high))
        fb.text(extrema, 228 - 8 * len(extrema), 35, grey)
        fb.text("B " + percent(s.gpu[-1] if s.gpu else None), 13, 115, cyan)
    elif s.page == 1:
        for i, (label, key) in enumerate(
            (
                ("CPU", "cpu"),
                ("GPU", "gpu"),
                ("RAM", "ram"),
                ("RX", "net_rx"),
                ("TX", "net_tx"),
            )
        ):
            y = 42 + 31 * i
            val = f[key]
            readout = percent(val) if i < 3 else "%d KB/s" % val
            fb.text(label, 12, y, grey)
            fb.text(readout, 228 - 8 * len(readout), y, white)
            fb.fill_rect(12, y + 13, 216, 4, grid)
            fraction = (
                (val or 0) / 100 if i < 3 else math.log(1 + val) / math.log(100001)
            )
            width = int(216 * min(1, fraction))
            if width:
                fb.fill_rect(12, y + 13, width, 4, amber if i % 2 == 0 else cyan)
    else:
        pulse = f["seq"] % 32
        for i in range(40):
            angle = i * math.pi / 20
            a, b = int(42 * math.cos(angle)), int(42 * math.sin(angle))
            x, y = 120 + a, 95 + b
            fb.line(x, y, x + a // 10, y + b // 10, cyan if i < pulse + 6 else grid)
        fb.text("AI", 113, 91, amber)
        fb.text(f["ai_label"], 120 - 4 * len(f["ai_label"]), 155, white)
        fb.text(f["ai_state"].upper(), 120 - 4 * len(f["ai_state"]), 177, cyan)
    fb.hline(9, 202, 222, accent)
    if s.muted:
        footer = "MTS-102   /   INTERLOCK"
    elif s.page == 0:
        footer = "GAIN %02d    TIME %s" % (s.level, TIMEBASE[s.mode])
    elif s.page == 1:
        footer = "%2d FPS    LINK %s" % (s.fps, s.link)
    else:
        footer = "TASK PULSE    %04d" % (f["seq"] % 10000)
    fb.text(footer, 10, 218, accent)


class Device:
    def __init__(self, send):
        self.console = Console()
        self.reader = LineReader()
        self.send = send
        self.last_host = self.last_demo = self.last_switch_report = None
        self.demo_seq = 0
        self.os_mask = 0

    def emit(self, name, value):
        try:
            self.send('{"v":1,"type":"event","name":"%s","value":%d}\n' % (name, value))
        except OSError:
            # Cable removal can race an input edge or a heartbeat.
            pass

    def step(self, now, chunk=b""):
        for frame in self.reader.feed(chunk):
            if frame["type"] != "telemetry":
                continue
            fresh = self.last_host is None or ticks_diff(now, self.last_host) > 3000
            if fresh:
                self.console.remote_mute = False
            if fresh or ticks_diff(now, self.last_switch_report) >= 1500:
                self.emit("toggle_mute", int(self.console.switch))
                self.last_switch_report = now
            self.last_host = now
            self.os_mask = frame.get("os_mask", 0)
            self.last_demo = None
            self.console.link = "USB"
            if frame["mute_req"] is not None:
                self.console.remote_mute = frame["mute_req"]
            self.console.sample(frame)
        if self.last_host is not None and ticks_diff(now, self.last_host) <= 3000:
            return
        self.last_host = None
        self.os_mask = 0
        self.console.link = "DEMO"
        self.console.remote_mute = False
        if self.last_demo is None or ticks_diff(now, self.last_demo) >= 125:
            self.last_demo = now
            self.console.sample(demo_frame(self.demo_seq))
            self.demo_seq = (self.demo_seq + 1) % 2147483648

    def input(self, name, value):
        if self.console.muted and name != "toggle_mute":
            return
        if (
            self.last_host is None
            or name == "toggle_mute"
            or not (self.os_mask & (1 << EVENTS.index(name)))
        ):
            self.console.event(name, value)
        if self.last_host is not None:
            self.emit(name, value)


class Inputs:
    transitions = (0, -1, 1, 0, 1, 0, 0, -1, -1, 0, 0, 1, 0, 1, -1, 0)

    def __init__(self, device):
        self.device = device
        self.keys = {
            k: pin(k, Pin.IN, pull=Pin.PULL_UP)
            for k in ("sw", "mute", "k1", "k2", "a", "b")
        }
        self.ab = self.position()
        self.edges = 0
        self.stable = {k: self.keys[k].value() for k in ("sw", "mute", "k1", "k2")}
        self.raw = self.stable.copy()
        self.changed = {k: ticks_ms() for k in self.stable}
        self.pressed = self.changed.copy()
        device.console.switch = not self.stable["mute"]
        for k in ("a", "b"):
            self.keys[k].irq(
                handler=self.rotary, trigger=Pin.IRQ_RISING | Pin.IRQ_FALLING
            )

    def position(self):
        return self.keys["a"].value() * 2 + self.keys["b"].value()

    def rotary(self, _):
        new = self.position()
        self.edges += self.transitions[self.ab * 4 + new]
        self.ab = new

    def step(self, now):
        token = disable_irq()
        direction = 1 if self.edges >= 0 else -1
        detents = abs(self.edges) // 4
        self.edges -= 4 * detents * direction
        enable_irq(token)
        for _ in range(detents):
            self.device.input("wheel_delta", direction)
        for key in self.stable:
            value = self.keys[key].value()
            if self.raw[key] != value:
                self.raw[key], self.changed[key] = value, now
            if self.stable[key] == value or ticks_diff(now, self.changed[key]) < 22:
                continue
            self.stable[key] = value
            if key == "mute":
                self.device.input("toggle_mute", int(not value))
            elif not value:
                self.pressed[key] = now
            elif key == "sw":
                self.device.input("wheel_press", 1)
            else:
                duration = ticks_diff(now, self.pressed[key])
                self.device.input(
                    "key" + key[1] + ("_long" if duration >= 650 else "_short"), 1
                )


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


def palette_for(brightness):
    result = []
    for rgb in COLORS:
        r, g, b = (v * (100, 72, 46)[brightness] // 100 for v in rgb)
        word = ((r & 248) << 8) | ((g & 252) << 3) | (b >> 3)
        result.append(((word & 255) << 8) | (word >> 8))
    return result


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
    device = Device(sys.stdout.write)
    inputs = Inputs(device)
    usb = USBInput(sys.stdin)
    screen = Display()
    led = neopixel.NeoPixel(pin("led"), 1)
    palettes = [palette_for(i) for i in range(3)]
    last_draw = None
    while True:
        now = ticks_ms()
        inputs.step(now)
        device.step(now, usb.read())
        if last_draw is None or ticks_diff(now, last_draw) >= 100:
            s = device.console
            if last_draw is not None:
                s.fps = round(1000 / ticks_diff(now, last_draw))
            last_draw = now
            draw_screen(screen.fb, s, palettes[s.brightness])
            screen.show()
            led[0] = (
                (0, 0, 0) if s.muted else ((12, 5, 0) if s.page == 0 else (0, 5, 8))
            )
            led.write()
        sleep_ms(2)


if __name__ == "__main__":
    if Pin is None:
        mock = Device(sys.stdout.write)
        mock.step(0)
        print(json.dumps(mock.console.data))
    else:
        run()
