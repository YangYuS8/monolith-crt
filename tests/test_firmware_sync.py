"""Exercise the single-file upload with simulated GPIO, CDC stdin, IRQ and time."""

import importlib.util
import io
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest

from companion.protocol import LineReader, encode
from firmware.main import demo_frame


@pytest.fixture
def board(monkeypatch):
    class Pin:
        IN, OUT, PULL_UP, IRQ_RISING, IRQ_FALLING = range(5)

        def __init__(self, number, mode, pull=None, value=1):
            self.number, self.level = number, value

        def value(self):
            return self.level

        def irq(self, **kwargs):
            self.handler = kwargs["handler"]

    machine = SimpleNamespace(
        Pin=Pin, SPI=object, disable_irq=lambda: 0, enable_irq=lambda token: None
    )
    monkeypatch.setitem(sys.modules, "machine", machine)
    monkeypatch.setitem(sys.modules, "neopixel", SimpleNamespace(NeoPixel=object))
    monkeypatch.setitem(sys.modules, "framebuf", SimpleNamespace())
    source = Path(__file__).resolve().parents[1] / "firmware" / "main.py"
    spec = importlib.util.spec_from_file_location("mock_board", source)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_host_watchdog_and_resume(board, monkeypatch):
    frame = dict(
        demo_frame(345), cpu=98.3, gpu=None, ai_label="HOST TEST", mute_req=True
    )
    stream = io.StringIO(encode(frame).decode() + "BAD\n")
    monkeypatch.setattr(sys, "stdin", stream)

    class Poll:
        def register(self, stream, mask):
            self.stream = stream

        def poll(self, timeout):
            assert timeout == 0
            return [1] if self.stream.tell() < len(self.stream.getvalue()) else []

    monkeypatch.setitem(sys.modules, "select", SimpleNamespace(poll=Poll, POLLIN=1))
    usb = board.USBInput(sys.stdin)
    output = io.StringIO()
    device = board.Device(output.write)
    device.step(0)
    assert device.console.link == "DEMO"
    device.step(100, usb.read())
    assert device.console.data == frame
    assert device.console.muted and device.console.link == "USB"
    device.step(3100, b'{"type":"telemetry"}\n')
    assert device.console.link == "USB"
    device.step(3101, usb.read())
    assert device.console.link == "DEMO" and not device.console.muted
    assert device.console.data != frame
    frame.update(mute_req=None, cpu=34.5)
    device.step(3226, encode(frame))
    assert device.console.cpu[-1] == 34.5
    assert len(LineReader().feed(output.getvalue().encode())) == 2


def test_real_debounce_encoder_and_maintained_interlock(board, monkeypatch):
    monkeypatch.setattr(board, "ticks_ms", lambda: 0)
    out = io.StringIO()
    device = board.Device(out.write)
    inputs = board.Inputs(device)
    device.step(10, encode(demo_frame(11)))

    def edge(key, value, now):
        inputs.keys[key].level = value
        inputs.step(now)
        inputs.step(now + 22)

    edge("k1", 0, 100)
    edge("k1", 1, 150)
    assert device.console.hold
    edge("k2", 0, 250)
    edge("k2", 1, 950)
    assert device.console.brightness == 1
    for k, v in (("a", 0), ("b", 0), ("a", 1), ("b", 1)):
        inputs.keys[k].level = v
        inputs.keys[k].handler(None)
    inputs.step(1000)
    assert abs(device.console.level - 50) == 2
    edge("mute", 0, 1200)
    device.step(1400, encode(dict(demo_frame(12), mute_req=False)))
    assert device.console.muted
    edge("sw", 0, 1500)
    edge("sw", 1, 1580)
    assert device.console.page == 0
    device.step(4500)
    assert device.console.muted
    events = LineReader().feed(out.getvalue().encode())
    assert [e["name"] for e in events] == [
        "toggle_mute",
        "key1_short",
        "key2_long",
        "wheel_delta",
        "toggle_mute",
    ]


def test_gpio_map(board):
    assert board.PINS == dict(
        sck=12,
        mosi=11,
        dc=9,
        cs=10,
        rst=8,
        a=4,
        b=5,
        sw=6,
        mute=7,
        k1=13,
        k2=14,
        led=15,
    )


def test_input_routing_on_mask_change_and_watchdog(board):
    output = io.StringIO()
    device = board.Device(output.write)
    frame = demo_frame(0)
    device.step(100, encode(dict(frame, os_mask=127)))
    device.input("wheel_delta", 1)
    device.input("key2_long", 1)
    device.input("toggle_mute", 1)
    device.input("key1_short", 1)
    assert device.console.muted and not device.console.hold
    assert (device.console.level, device.console.brightness) == (50, 0)
    assert [e["name"] for e in LineReader().feed(output.getvalue().encode())] == [
        "toggle_mute",
        "wheel_delta",
        "key2_long",
        "toggle_mute",
    ]
    device.input("toggle_mute", 0)
    device.step(200, encode(frame))  # legacy host during a live connection
    assert device.os_mask == 0
    device.input("key2_long", 1)
    assert device.console.brightness == 1
    device.step(300, encode(dict(frame, os_mask=32)))
    device.step(3300)
    assert device.os_mask == 32
    device.input("wheel_delta", 1)
    assert device.console.level == 50
    device.step(3301)
    assert device.os_mask == 0 and device.console.link == "DEMO"
    device.input("wheel_delta", 1)
    assert device.console.level == 52


def test_refresh_switch_state_after_host_restart(board):
    sent = []
    device = board.Device(sent.append)
    device.console.switch = True
    for t in (0, 1000, 1500):
        device.step(t, encode(demo_frame(1)))
    assert [e["value"] for e in LineReader().feed("".join(sent).encode())] == [1, 1]
