import json
import runpy
import sys
from types import SimpleNamespace

import pytest

from firmware import diag_hardware as diag
from firmware import main


class Buffer:
    def __init__(self):
        self.calls = []

    def __getattr__(self, name):
        return lambda *args: self.calls.append((name, *args))


def test_perimeter_orientation_and_swatches():
    fb = Buffer()
    diag.calibration(fb)
    assert ("rect", 0, 0, 240, 240, 65535) in fb.calls
    assert {"TL", "BR", "RGB", "BGR"} <= {c[1] for c in fb.calls if c[0] == "text"}
    fills = [c[-1] for c in fb.calls if c[0] == "fill_rect"]
    assert fills == list(diag.BARS + diag.BARS[:3] + diag.BARS[2::-1])
    assert fills[:3] == [0x00F8, 0xE007, 0x1F00]
    assert diag.PINS == main.PINS


def test_led_sweep():
    class LED:
        def __setitem__(self, i, color):
            assert i == 0
            self.color = color

        def write(self):
            colors.append(self.color)

    led, colors, index = LED(), [], 0
    for _ in range(6):
        index = diag.sweep_step(led, index)
    assert index == 0
    assert colors == [
        (32, 0, 0),
        (0, 32, 0),
        (0, 0, 32),
        (32, 12, 0),
        (0, 20, 20),
        (0, 0, 0),
    ]


def test_encoder_directions_and_switch_matrix():
    levels = dict.fromkeys(diag.SWITCHES + ("a", "b"), 1)
    pins = {k: SimpleNamespace(value=lambda k=k: levels[k]) for k in levels}
    matrix = diag.Matrix(pins)
    for switch in diag.SWITCHES:
        for level in (0, 0, 1):
            levels[switch] = level
            matrix.poll()
        assert matrix.snapshot()["count"][switch] == 2
    for sequence, count, label in [
        (("b", "a", "b", "a"), -1, "CCW -"),
        (("a", "b", "a", "b"), 0, "CW +"),
    ]:
        for key in sequence:
            levels[key] ^= 1
            matrix.rotary(None)
        row = matrix.snapshot()
        assert (row["detents"], row["direction"]) == (count, label)
    assert row["count"]["a"] == row["count"]["b"] == 4
    fb = Buffer()
    diag.draw_matrix(fb, row)
    texts = [c[1] for c in fb.calls if c[0] == "text"]
    assert all(
        any(name in text for text in texts)
        for name in (*diag.NAMES, "EC11 A", "EC11 B", "CW +")
    )


def test_partial_ping_and_resync():
    reader, output = diag.PingReader(), []
    reader.feed(
        b"x" * 256
        + b'{"v":1,"type":"ping"}\n{}\n\xff\n{"v":true,"type":"ping"}\n{"v":1,',
        output.append,
    )
    assert not output
    reader.feed(b'"type":"ping"}\r\n', output.append)
    assert output == ['{"v":1,"type":"pong","pins_ok":true}\n']


def test_standalone_selftest(capsys):
    runpy.run_path(diag.__file__, run_name="__main__")
    assert json.loads(capsys.readouterr().out) == {
        "v": 1,
        "type": "pong",
        "pins_ok": True,
    }


def test_cdc_interrupt_restored_on_failure(monkeypatch):
    calls = []
    monkeypatch.setitem(
        sys.modules, "micropython", SimpleNamespace(kbd_intr=calls.append)
    )

    def fail():
        assert calls == [-1]
        raise OSError("unplugged")

    monkeypatch.setattr(main, "_run_device", fail)
    with pytest.raises(OSError):
        main.run()
    assert calls == [-1, 3]


def test_bench_loop_streams_matrix_and_pong(monkeypatch, capsys):
    class Pin:
        IN, OUT, PULL_UP, IRQ_RISING, IRQ_FALLING = range(5)

        def __init__(self, number, mode, **kwargs):
            self.number = number
            self.level = 1
            pins[number] = self

        def value(self):
            return self.level

        def irq(self, *, handler, **kwargs):
            self.handler = handler

    class Pixel(list):
        def write(self):
            sweep.append(self[0])

    times = iter(range(0, 3000, 500))
    pins, sweep, shown = {}, [], []
    fb = Buffer()
    monkeypatch.setattr(diag, "Pin", Pin)
    monkeypatch.setattr(diag, "disable_irq", lambda: 0, raising=False)
    monkeypatch.setattr(diag, "enable_irq", lambda token: None, raising=False)
    monkeypatch.setattr(
        diag,
        "neopixel",
        SimpleNamespace(NeoPixel=lambda pin, n: Pixel([None])),
        raising=False,
    )
    monkeypatch.setattr(
        diag, "Display", lambda: SimpleNamespace(fb=fb, show=lambda: shown.append(1))
    )
    chunks = iter([b'{"v":1,', b'"type":"ping"}\n'])
    monkeypatch.setattr(
        diag, "USBInput", lambda stream: SimpleNamespace(read=lambda: next(chunks, b""))
    )
    monkeypatch.setattr(diag, "ticks_ms", lambda: next(times))
    monkeypatch.setattr(diag, "sleep_ms", lambda ms: setattr(pins[7], "level", 0))
    with pytest.raises(StopIteration):
        diag.run()
    assert sweep == list(diag.SWEEP) + [(0, 0, 0)] and len(shown) == 6
    frames = list(map(json.loads, capsys.readouterr().out.splitlines()))
    assert frames[1] == {"v": 1, "type": "pong", "pins_ok": True}
    assert frames[-1]["level"]["mute"] == 0 and frames[-1]["count"]["mute"] == 1
    assert pins[4].handler is pins[5].handler is None
