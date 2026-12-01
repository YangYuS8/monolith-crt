import json

import pytest

from companion.protocol import LIMIT, LineReader, encode
from firmware.main import EVENTS, demo_frame


def test_short_ascii_line_and_roundtrip():
    frame = dict(demo_frame(42), ai_label='"\\' * 5, net_rx=9999999)
    line = encode(frame)
    assert len(line) <= LIMIT and line.count(b"\n") == 1 and b": " not in line
    assert LineReader().feed(line) == [frame]


def test_maximum_telemetry_with_mask_fits_wire_limit():
    frame = dict(
        demo_frame(0),
        seq=2147483647,
        ai_state="rendering",
        ai_label='"\\' * 5,
        cpu=100.0,
        gpu=100.0,
        ram=100.0,
        net_rx=9999999,
        net_tx=9999999,
        mute_req=False,
        os_mask=127,
    )
    line = encode(frame)
    assert len(line) <= 256 and LineReader().feed(line) == [frame]


def test_bounds_and_legacy_activity():
    frame = dict(
        demo_frame(0),
        cpu=-30,
        gpu=None,
        ram=1e4,
        seq=-40,
        net_tx=1e10,
        ai_label="机器ABCDEFGHIJ",
        ai_state="active",
    )
    (parsed,) = LineReader().feed(encode(frame))
    assert (parsed["cpu"], parsed["gpu"], parsed["ram"], parsed["seq"]) == (
        0,
        None,
        100,
        0,
    )
    assert (parsed["net_tx"], parsed["ai_label"], parsed["ai_state"]) == (
        9999999,
        "??ABCDEFGH",
        "busy",
    )


@pytest.mark.parametrize(
    ("key", "value"),
    [
        ("cpu", float("nan")),
        ("gpu", float("inf")),
        ("ram", True),
        ("mute_req", 1),
        ("os_mask", -1),
        ("os_mask", 128),
        ("os_mask", True),
        ("os_mask", 32.0),
        ("os_mask", None),
        ("ai_label", 1),
        ("ai_state", "unknown"),
        ("type", "other"),
        ("v", True),
        ("v", 2),
    ],
)
def test_invalid_fields(key, value):
    data = dict(demo_frame(9), **{key: value})
    with pytest.raises(ValueError):
        encode(data)
    if key == "os_mask":
        assert LineReader().feed(json.dumps(data).encode() + b"\n") == []


@pytest.mark.parametrize("name", EVENTS)
def test_event_input(name):
    obj = dict(v=1, type="event", name=name, value=-1 if name == "wheel_delta" else 1)
    assert LineReader().feed(encode(obj)) == [obj]


@pytest.mark.parametrize(
    ("name", "value"),
    [
        ("toggle_mute", -1),
        ("wheel_delta", 0),
        ("key1_short", True),
        ("wheel_press", 2),
        ("fake", 1),
    ],
)
def test_invalid_event(name, value):
    data = json.dumps(dict(v=1, type="event", name=name, value=value)).encode() + b"\n"
    assert LineReader().feed(data) == []


def test_partial_frames_limits_and_resync():
    obj = demo_frame(3)
    line = encode(obj)
    reader = LineReader()
    assert reader.feed(b"x" * 3000 + line) == []
    assert reader.feed(b"\xff\n[]\n{}\noops\n" + line[:10]) == []
    assert reader.feed(line[10:] + line.replace(b"\n", b"\r\n")) == [obj, obj]
    assert reader.feed(b" " * (LIMIT - len(line)) + line) == [obj]
    assert reader.feed(b" " * (LIMIT - len(line) + 1) + line) == []
