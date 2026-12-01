"""Host action routing and opt-in Windows endpoints. No device is opened on import."""

import ctypes
import logging
import sys
from dataclasses import dataclass
from typing import Protocol

from firmware.main import EVENTS

from .config import MEDIA_KEYS, PANEL_EVENTS, ActionConfig, parse_hotkey


class ActionBackend(Protocol):
    def set_mic_mute(self, muted: bool): ...
    def set_master_mute(self, muted: bool): ...
    def toggle_mute(self, mic: bool): ...
    def adjust_master_volume(self, delta_steps: int, step_pct: int): ...
    def send_hotkey(self, combo: str): ...
    def media_key(self, action: str): ...


@dataclass
class DryRunBackend:
    mic_muted: bool = False
    master_muted: bool = False
    volume: float = 0.5
    last_keys: tuple = ()

    def set_mic_mute(self, muted):
        self.mic_muted = muted

    def set_master_mute(self, muted):
        self.master_muted = muted

    def toggle_mute(self, mic):
        if mic:
            self.set_mic_mute(not self.mic_muted)
        else:
            self.set_master_mute(not self.master_muted)

    def adjust_master_volume(self, delta_steps, step_pct):
        self.volume = max(0.0, min(1.0, self.volume + delta_steps * step_pct / 100))

    def send_hotkey(self, combo):
        self.last_keys = parse_hotkey(combo)

    def media_key(self, action):
        self.last_keys = (MEDIA_KEYS[action],)


class KeyboardInput(ctypes.Structure):
    _fields_ = [
        ("vk", ctypes.c_uint16),
        ("scan", ctypes.c_uint16),
        ("flags", ctypes.c_uint32),
        ("time", ctypes.c_uint32),
        ("extra", ctypes.c_size_t),
    ]


class MouseInput(ctypes.Structure):
    _fields_ = [
        ("dx", ctypes.c_int32),
        ("dy", ctypes.c_int32),
        ("data", ctypes.c_uint32),
        ("flags", ctypes.c_uint32),
        ("time", ctypes.c_uint32),
        ("extra", ctypes.c_size_t),
    ]


class InputData(ctypes.Union):
    _fields_ = [("keyboard", KeyboardInput), ("mouse", MouseInput)]


class Input(ctypes.Structure):
    _fields_ = [("type", ctypes.c_uint32), ("data", InputData)]


def _send_keys(keys):
    if not hasattr(ctypes, "WinDLL"):
        raise OSError("Global hotkeys require a Windows desktop")
    send = ctypes.WinDLL("user32", use_last_error=True).SendInput
    send.argtypes = [ctypes.c_uint, ctypes.POINTER(Input), ctypes.c_int]
    send.restype = ctypes.c_uint
    extended = {37, 38, 39, 40, 46, 0x5B, *MEDIA_KEYS.values()}
    events = []
    for release, order in ((0, keys), (2, reversed(keys))):
        for vk in order:
            key = KeyboardInput(vk=vk, flags=release | int(vk in extended))
            events.append(Input(1, InputData(keyboard=key)))
    batch = (Input * len(events))(*events)
    sent = send(len(batch), batch, ctypes.sizeof(Input))
    if sent != len(batch):
        error = ctypes.get_last_error()
        # Release only the keys whose down event was accepted without its key-up.
        held = min(sent, len(batch) - sent)
        if held:
            cleanup = (Input * held)(*events[-held:])
            send(held, cleanup, ctypes.sizeof(Input))
        raise OSError(error, "SendInput did not accept the full key sequence")


def _use_endpoint(mic, operation):
    from comtypes import CLSCTX_ALL
    from pycaw.api.endpointvolume import IAudioEndpointVolume
    from pycaw.constants import EDataFlow, ERole
    from pycaw.utils import AudioUtilities

    enumerator = AudioUtilities.GetDeviceEnumerator()
    flow = EDataFlow.eCapture if mic else EDataFlow.eRender
    device = enumerator.GetDefaultAudioEndpoint(flow.value, ERole.eMultimedia.value)
    interface = device.Activate(IAudioEndpointVolume._iid_, CLSCTX_ALL, None)
    return operation(interface.QueryInterface(IAudioEndpointVolume))


class WindowsActionBackend:
    def _audio(self, mic, operation):
        if sys.platform != "win32":
            raise OSError("Core Audio requires Windows")
        import comtypes

        initialized = False
        try:
            comtypes.CoInitialize()
            initialized = True
        except OSError as exc:
            # RPC_E_CHANGED_MODE means the thread already has a usable apartment.
            if exc.winerror != -2147417850:
                raise
        try:
            return _use_endpoint(mic, operation)
        finally:
            if initialized:
                comtypes.CoUninitialize()

    def set_mic_mute(self, muted):
        self._audio(True, lambda ep: ep.SetMute(int(muted), None))

    def set_master_mute(self, muted):
        self._audio(False, lambda ep: ep.SetMute(int(muted), None))

    def toggle_mute(self, mic):
        self._audio(mic, lambda ep: ep.SetMute(int(not ep.GetMute()), None))

    def adjust_master_volume(self, delta_steps, step_pct):
        def adjust(ep):
            level = ep.GetMasterVolumeLevelScalar() + delta_steps * step_pct / 100
            ep.SetMasterVolumeLevelScalar(max(0.0, min(1.0, level)), None)

        self._audio(False, adjust)

    def send_hotkey(self, combo):
        _send_keys(parse_hotkey(combo))

    def media_key(self, action):
        _send_keys((MEDIA_KEYS[action],))


class ActionEngine:
    def __init__(self, config=None, backend: ActionBackend | None = None):
        self.config = config or ActionConfig()
        self.backend = backend if backend is not None else DryRunBackend()
        self.enabled = self.config.enabled
        self.error = None
        self.last_guard = None

    @property
    def os_mask(self):
        mask = 0
        if self.enabled:
            for index, name in enumerate(EVENTS[1:], start=1):
                binding = self.config.bindings[name]
                if binding not in PANEL_EVENTS and binding not in (
                    "panel_gain",
                    "panel_only",
                ):
                    mask |= 1 << index
        return mask

    @property
    def badge(self):
        if not self.enabled:
            return "OS: OFF"
        if self.error:
            return "OS: ERROR"
        guard = self.config.bindings["toggle_mute"]
        parts = {"mic_mute": ["MIC"], "master_mute": ["MASTER"], "panel_only": []}[
            guard
        ]
        if self.config.bindings["wheel_delta"] == "master_volume":
            parts.append("VOL")
        return "OS: " + ("+".join(parts) or "ON")

    def dispatch(self, state, name, value=1, *, physical=False):
        if name == "toggle_mute":
            if physical:
                state.event(name, value)
            else:
                state.remote_mute = not state.remote_mute
        elif state.muted:
            return
        if not self.enabled:
            if name != "toggle_mute":
                state.event(name, value)
            return
        binding = self.config.bindings[name]
        if binding in PANEL_EVENTS:
            state.event(PANEL_EVENTS[binding])
        elif binding == "panel_gain":
            state.event(name, value)
        elif binding != "panel_only":
            if name == "toggle_mute" and not state.muted and self.last_guard is False:
                # Repeated unlocked heartbeats must preserve a push-key mute choice.
                return
            try:
                self._os_action(binding, state.muted, value)
                if name == "toggle_mute":
                    self.last_guard = state.muted
                self.error = None
            except Exception as exc:
                # Dependency, COM device and desktop access can all disappear at runtime.
                if str(exc) != self.error:
                    logging.getLogger(__name__).warning(
                        "OS action %s failed: %s", binding, exc
                    )
                self.error = str(exc)

    def _os_action(self, binding, muted, value):
        if binding == "mic_mute":
            self.backend.set_mic_mute(muted)
        elif binding == "master_mute":
            self.backend.set_master_mute(muted)
        elif binding == "master_volume":
            self.backend.adjust_master_volume(value, self.config.volume_step)
        elif binding in MEDIA_KEYS:
            self.backend.media_key(binding)
        elif binding.startswith("hotkey:"):
            self.backend.send_hotkey(binding.removeprefix("hotkey:"))
        else:
            self.backend.toggle_mute(binding == "mic_mute_toggle")
