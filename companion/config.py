"""Validated host-only bindings. Protocol v1 continues to carry physical events."""

import json
from dataclasses import dataclass, field
from pathlib import Path
from string import ascii_lowercase, digits

DEFAULT_PATH = Path(__file__).with_name("config.json")
PANEL_EVENTS = {
    "hold_trace": "key1_short",
    "reset_gain": "key1_long",
    "cycle_timebase": "key2_short",
    "cycle_brightness": "key2_long",
    "cycle_page": "wheel_press",
}
DEFAULT_BINDINGS = {
    "toggle_mute": "mic_mute",
    "wheel_delta": "master_volume",
    **{event: action for action, event in PANEL_EVENTS.items()},
}
MEDIA_KEYS = {"media_play_pause": 0xB3, "media_next": 0xB0, "media_prev": 0xB1}
MODIFIERS = {"ctrl": 0x11, "shift": 0x10, "alt": 0x12, "win": 0x5B}
KEYS = {
    **{key: ord(key.upper()) for key in ascii_lowercase + digits},
    **{"f%d" % n: 0x6F + n for n in range(1, 13)},
    "enter": 13,
    "space": 32,
    "tab": 9,
    "esc": 27,
    "left": 37,
    "up": 38,
    "right": 39,
    "down": 40,
    "delete": 46,
}


def parse_hotkey(combo):
    *modifiers, key = [part.strip().lower() for part in combo.split("+")]
    if (
        key not in KEYS
        or any(m not in MODIFIERS for m in modifiers)
        or len(set(modifiers)) != len(modifiers)
    ):
        raise ValueError(f"invalid hotkey {combo!r}: expected modifiers + one key")
    return (*[MODIFIERS[m] for m in modifiers], KEYS[key])


@dataclass
class ActionConfig:
    enabled: bool = False
    volume_step: int = 2
    bindings: dict = field(default_factory=lambda: DEFAULT_BINDINGS.copy())


def _object(value, allowed, path):
    if not isinstance(value, dict):
        raise ValueError(f"{path} must be an object")
    unknown = value.keys() - allowed
    if unknown:
        raise ValueError(f"{path}: unknown field {sorted(unknown)[0]!r}")
    return value


def load_config(path=None, *, enable_actions=False):
    path = Path(path) if path is not None else DEFAULT_PATH
    try:
        data = json.loads(path.read_text(encoding="utf-8-sig"))
    except FileNotFoundError:
        data = {}
    except (OSError, ValueError) as exc:
        raise ValueError(f"{path}: {exc}") from exc
    _object(data, {"actions"}, "config")
    actions = _object(
        data.get("actions", {}), {"enabled", "volume_step", "bindings"}, "actions"
    )
    enabled = actions.get("enabled", False)
    if type(enabled) is not bool:
        raise ValueError("actions.enabled must be true or false")
    step = actions.get("volume_step", 2)
    if type(step) is not int or not 1 <= step <= 10:
        raise ValueError("actions.volume_step must be an integer from 1 to 10")
    bindings = DEFAULT_BINDINGS.copy()
    for event, value in _object(
        actions.get("bindings", {}), bindings.keys(), "actions.bindings"
    ).items():
        if event == "toggle_mute":
            allowed = ("mic_mute", "master_mute", "panel_only")
        elif event == "wheel_delta":
            allowed = ("master_volume", "panel_gain")
        elif isinstance(value, str) and value.startswith("hotkey:"):
            parse_hotkey(value.removeprefix("hotkey:"))
            allowed = (value,)
        else:
            allowed = (
                *PANEL_EVENTS,
                *MEDIA_KEYS,
                "mic_mute_toggle",
                "master_mute_toggle",
            )
        if value not in allowed:
            raise ValueError(f"actions.bindings.{event}: invalid binding {value!r}")
        bindings[event] = value
    return ActionConfig(enabled or enable_actions, step, bindings)
