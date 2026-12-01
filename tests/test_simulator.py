"""Tk integration at a resized viewport, using synthetic input without moving the pointer."""

import queue
import threading
from types import SimpleNamespace

import pytest

from companion.simulator import Simulator
from companion.telemetry import Sampler
from firmware.main import Console


def test_window_hit_regions_and_hardware_mirror():
    tk = pytest.importorskip("tkinter")
    try:
        root = tk.Tk()
    except tk.TclError as exc:
        pytest.skip(str(exc))
    root.withdraw()
    state = Console()
    sampler = Sampler(True)
    published = []
    bridge = SimpleNamespace(
        events=queue.Queue(), connected=threading.Event(), publish=published.append
    )
    try:
        ui = Simulator(root, state, sampler, bridge)
        root.geometry("600x468+10000+10000")
        root.deiconify()
        root.update()
        ui.paint()
        assert ui.photo.width() == 600 and ui.scale == 0.5

        def click(x, y):
            for kind in ("ButtonPress", "ButtonRelease"):
                ui.canvas.event_generate("<%s-1>" % kind, x=x // 2, y=y // 2)

        click(839, 175)
        assert state.hold
        click(959, 175)
        assert state.mode == 2
        click(1006, 495)
        assert state.page == 1
        click(659, 173)
        assert state.muted
        click(659, 173)
        ui.keypress(SimpleNamespace(keysym="Up", keycode=38, state=0))
        assert state.level == 52
        ui.keypress(SimpleNamespace(keysym="exclam", keycode=49, state=1))
        assert state.level == 50
        bridge.events.put(dict(type="event", name="wheel_press", value=1))
        bridge.events.put(dict(type="event", name="toggle_mute", value=1))
        bridge.connected.set()
        ui.last_sample = 0
        ui.tick()
        assert state.page == 2 and state.muted and state.link == "USB"
        assert published[-1]["mute_req"] is False
    finally:
        root.destroy()
        sampler.close()
