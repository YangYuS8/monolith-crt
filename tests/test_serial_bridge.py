import queue
import threading
from types import SimpleNamespace

import pytest

from companion import serial_bridge as sb
from companion.protocol import encode
from firmware.main import demo_frame


def test_discovery(monkeypatch):
    monkeypatch.setattr(sb.serial, "Serial", lambda *a, **k: a)
    monkeypatch.setattr(
        sb.list_ports,
        "comports",
        lambda: [
            SimpleNamespace(vid=1, device="COM2"),
            SimpleNamespace(vid=0x303A, device="COM9"),
        ],
    )
    assert sb.open_port("auto") == ("COM9", 115200)
    assert sb.open_port("COM8") == ("COM8", 115200)
    monkeypatch.setattr(sb.list_ports, "comports", lambda: [])
    with pytest.raises(OSError):
        sb.open_port("auto")


def test_thread_reconnect_and_latest_frame():
    writes = queue.Queue()
    ready = threading.Event()

    class Fake:
        closed = False

        def __init__(self):
            self.input = [
                b"bad\n" + b'{"v":1,"type":"event",',
                b'"name":"wheel_delta","value":-1}\n',
            ]

        def read(self, size):
            if self.input:
                return self.input.pop(0)
            ready.wait(0.01)
            return b""

        def write(self, line):
            writes.put(line)
            return len(line)

        def close(self):
            self.closed = True

    fake = Fake()
    attempts = []

    def opener(port):
        attempts.append(port)
        if len(attempts) == 1:
            raise OSError("unplugged")
        return fake

    bridge = sb.Bridge("COM8", opener)
    bridge.publish(demo_frame(1))
    bridge.publish(demo_frame(2))
    bridge.start()
    try:
        assert bridge.events.get(timeout=2)["value"] == -1
        assert bridge.connected.wait(0.5)
        assert writes.get(timeout=1) == encode(demo_frame(2))
        assert attempts == ["COM8", "COM8"]
    finally:
        ready.set()
        bridge.close()
    assert fake.closed and not bridge.connected.is_set()
