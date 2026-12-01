import json
from pathlib import Path

import pytest

from companion import app, config
from companion.actions import ActionEngine, DryRunBackend
from firmware.main import Console


def test_defaults_example_and_override(monkeypatch, tmp_path):
    path = tmp_path / "config.json"
    monkeypatch.setattr(config, "DEFAULT_PATH", path)
    defaults = config.load_config()
    assert not defaults.enabled and defaults.volume_step == 2
    assert (
        config.load_config(Path(app.__file__).with_name("config.example.json"))
        == defaults
    )
    assert config.load_config(enable_actions=True).enabled
    path.write_text(json.dumps({"actions": {"enabled": True, "volume_step": 9}}))
    assert config.load_config().enabled and config.load_config().volume_step == 9


@pytest.mark.parametrize(
    "data",
    [
        [],
        {"other": 1},
        {"actions": None},
        {"actions": {"enabled": 1}},
        {"actions": {"volume_step": True}},
        {"actions": {"volume_step": 11}},
        {"actions": {"volume_step": 0}},
        {"actions": {"bindings": {"wheel_delta": "mic_mute"}}},
        {"actions": {"bindings": {"toggle_mute": "mic_mute_toggle"}}},
        {"actions": {"bindings": {"key1_short": "hotkey:ctrl++a"}}},
        {"actions": {"bindings": {"key3": "cycle_page"}}},
    ],
)
def test_invalid_config(data, tmp_path):
    path = tmp_path / "bad.json"
    path.write_text(json.dumps(data))
    with pytest.raises(ValueError):
        config.load_config(path)


def test_hotkeys():
    assert config.parse_hotkey("Ctrl + Shift + M") == (17, 16, 77)
    assert config.parse_hotkey("alt+win+f12") == (18, 91, 123)
    assert config.parse_hotkey("0") == (48,)
    for combo in ("", "ctrl+ctrl+a", "ctrl", "a+b", "f13", "ß"):
        with pytest.raises(ValueError):
            config.parse_hotkey(combo)


@pytest.mark.parametrize(
    "target,field", [("mic_mute", "mic_muted"), ("master_mute", "master_muted")]
)
def test_physical_absolute_guard_and_remote_interlock(target, field):
    settings = config.ActionConfig(enabled=True)
    settings.bindings["toggle_mute"] = target
    backend = DryRunBackend()
    engine = ActionEngine(settings, backend)
    state = Console()
    for value in (0, 1, 1, 0, 0):
        engine.dispatch(state, "toggle_mute", value, physical=True)
        assert getattr(backend, field) is bool(value)
    engine.dispatch(state, "toggle_mute")
    engine.dispatch(state, "toggle_mute", 0, physical=True)
    engine.dispatch(state, "wheel_delta")
    assert getattr(backend, field) and backend.volume == 0.5


def test_custom_bindings_and_panel_fallback():
    settings = config.ActionConfig(volume_step=10)
    settings.bindings.update(
        key1_short="cycle_page",
        key1_long="hotkey:ctrl+1",
        key2_short="media_prev",
        key2_long="master_mute_toggle",
    )
    backend = DryRunBackend()
    engine, state = ActionEngine(settings, backend), Console()
    engine.dispatch(state, "key1_short")
    assert state.hold and state.page == 0
    engine.enabled = True
    engine.dispatch(state, "key1_short")
    assert state.page == 1
    engine.dispatch(state, "key1_long")
    assert backend.last_keys == (17, 49)
    engine.dispatch(state, "key2_short")
    assert backend.last_keys == (0xB1,)
    engine.dispatch(state, "key2_long")
    assert backend.master_muted
    engine.dispatch(state, "wheel_delta", -1)
    assert backend.volume == pytest.approx(0.4) and state.level == 50
    engine.dispatch(state, "wheel_delta", -9)
    assert backend.volume == 0
    engine.dispatch(state, "wheel_delta", 15)
    assert backend.volume == 1
    settings.bindings["wheel_delta"] = "panel_gain"
    settings.bindings["toggle_mute"] = "panel_only"
    engine.dispatch(state, "wheel_delta", 1)
    engine.dispatch(state, "toggle_mute")
    assert state.level == 52 and state.muted and not backend.mic_muted


def test_mask_tracks_only_os_bindings():
    actions = ActionEngine()
    assert actions.os_mask == 0
    actions.enabled = True
    assert actions.os_mask == 32
    actions.config.bindings.update(
        toggle_mute="master_mute",
        wheel_delta="panel_gain",
        key1_short="media_play_pause",
        key2_long="hotkey:ctrl+m",
        wheel_press="master_mute_toggle",
    )
    assert actions.os_mask == 2 + 16 + 64
    actions.enabled = False
    assert actions.os_mask == 0


def test_backend_failure_keeps_panel_alive(monkeypatch):
    backend = DryRunBackend()

    def fail(value):
        raise OSError("device missing")

    monkeypatch.setattr(backend, "set_mic_mute", fail)
    state = Console()
    engine = ActionEngine(config.ActionConfig(enabled=True), backend)
    engine.dispatch(state, "toggle_mute", 1, physical=True)
    assert state.muted and engine.badge == "OS: ERROR"


def test_snapshot_never_constructs_real_backend(monkeypatch, tmp_path):
    def unexpected():
        pytest.fail("snapshot requested a real backend")

    seen = []
    monkeypatch.setattr(app, "WindowsActionBackend", unexpected)
    monkeypatch.setattr(
        app, "snapshot", lambda path, state, sampler, engine: seen.append(engine)
    )
    app.main(["--snapshot-dir", str(tmp_path), "--demo", "--enable-actions"])
    assert seen[0].enabled and isinstance(seen[0].backend, DryRunBackend)


def test_sendinput_abi_and_release_order(monkeypatch):
    import ctypes
    from types import SimpleNamespace

    from companion.actions import _send_keys

    received = []

    def send(count, batch, struct_size):
        assert struct_size == (40 if ctypes.sizeof(ctypes.c_void_p) == 8 else 28)
        assert all(item.type == 1 for item in batch)
        received.append([(i.data.keyboard.vk, i.data.keyboard.flags) for i in batch])
        return count

    monkeypatch.setattr(
        ctypes,
        "WinDLL",
        lambda *a, **kw: SimpleNamespace(SendInput=send),
        raising=False,
    )
    _send_keys(config.parse_hotkey("win+shift+m"))
    _send_keys((config.MEDIA_KEYS["media_next"],))
    assert received == [
        [(91, 1), (16, 0), (77, 0), (77, 2), (16, 2), (91, 3)],
        [(0xB0, 1), (0xB0, 3)],
    ]


def test_pill_and_serial_events_share_routing():
    import queue
    import threading
    from types import SimpleNamespace

    from companion.protocol import LineReader, encode
    from companion.simulator import Simulator
    from companion.telemetry import Sampler
    from firmware.main import Device

    tk = pytest.importorskip("tkinter")
    try:
        root = tk.Tk()
    except tk.TclError as exc:
        pytest.skip(str(exc))
    root.withdraw()
    backend = DryRunBackend()
    actions = ActionEngine(backend=backend)
    sampler = Sampler(True)
    events = queue.Queue()
    reader = LineReader()

    def receive(line):
        for event in reader.feed(line.encode()):
            events.put(event)

    board = Device(receive)
    bridge = SimpleNamespace(
        events=events,
        connected=threading.Event(),
        publish=lambda frame: board.step(100, encode(frame)),
    )
    try:
        ui = Simulator(root, Console(), sampler, bridge, actions)
        event = SimpleNamespace(x=600, y=59)
        ui.press(event)
        ui.release(event)
        assert actions.badge == "OS: MIC+VOL"
        ui.tick()
        assert board.os_mask == 32
        board.input("wheel_delta", -1)
        board.input("key2_long", 1)
        board.input("toggle_mute", 1)
        bridge.connected.set()
        ui.tick()
        assert backend.volume == 0.48 and backend.mic_muted and ui.state.muted
        assert board.console.muted and board.console.level == ui.state.level == 50
        assert board.console.brightness == ui.state.brightness == 1
        ui.press(event)
        ui.release(event)
        assert actions.badge == "OS: OFF"
        ui.tick()
        assert board.os_mask == 0
    finally:
        root.destroy()
        sampler.close()
