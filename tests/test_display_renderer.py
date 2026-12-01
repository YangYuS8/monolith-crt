import pytest
from PIL import Image, ImageStat

from companion.display_renderer import render
from companion.simulator import faceplate
from firmware.main import COLORS, Console, demo_frame


@pytest.fixture
def state():
    s = Console()
    for i in range(60):
        s.sample(demo_frame(i))
    return s


@pytest.mark.parametrize("page", range(4))
def test_native_pages(state, page):
    state.page = page % 3
    state.switch = page == 3
    img = render(state)
    assert img.mode == "RGB" and img.size == (240, 240)
    assert img.getbbox() == (0, 0, 240, 240)
    assert img.getpixel((10, 27)) == COLORS[6 if page == 3 else 0]
    assert len(img.getcolors(240 * 240)) > 10


def test_lock_and_hold(state):
    before = render(state).tobytes()
    state.event("key1_short")
    frozen = render(state).tobytes()
    assert before != frozen
    state.sample(demo_frame(101))
    assert render(state).tobytes() == frozen
    state.event("toggle_mute")
    assert render(state).tobytes() != frozen
    state.event("wheel_press")
    assert state.page == 0
    state.event("toggle_mute", 0)
    assert render(state).tobytes() == frozen


def test_gain_timebase_reset_brightness(state):
    normal = render(state)
    state.event("key2_short")
    assert render(state).tobytes() != normal.tobytes()
    state.event("wheel_delta", -1)
    assert state.level == 48
    state.event("key1_long")
    assert (state.level, state.low, state.high) == (50, None, None)
    bright = ImageStat.Stat(render(state)).mean
    state.event("key2_long")
    assert all(x < y for x, y in zip(ImageStat.Stat(render(state)).mean, bright))


def test_guard_and_board_lamp(state):
    running = faceplate(state)
    state.remote_mute = True
    muted = faceplate(state)
    assert (
        running.crop((555, 102, 750, 200)).tobytes()
        != muted.crop((555, 102, 750, 200)).tobytes()
    )
    assert muted.getpixel((441, 712)) == COLORS[6]
    assert muted.size == (1200, 936)


def test_repeatable_headless_capture(tmp_path):
    from companion.app import main

    main(["--snapshot-dir", str(tmp_path), "--demo"])
    first = {f.name: f.read_bytes() for f in tmp_path.glob("*.png")}
    assert set(first) == {"scope.png", "system.png", "ai.png", "mute.png"}
    main(["--snapshot-dir", str(tmp_path), "--demo"])
    assert all((tmp_path / name).read_bytes() == data for name, data in first.items())
    with Image.open(tmp_path / "ai.png") as img:
        assert img.info["dpi"][0] == pytest.approx(254, abs=0.1)
