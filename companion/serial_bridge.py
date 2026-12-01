"""One background thread owns each serial connection. Transmit only the latest sample."""

import queue
import time
from threading import Event, Lock, Thread
from typing import Protocol

import serial
from serial.tools import list_ports

from .protocol import LineReader, encode


class Transport(Protocol):
    def read(self, size: int) -> bytes: ...
    def write(self, data: bytes) -> int: ...
    def close(self) -> None: ...


def open_port(port: str) -> Transport:
    if port.lower() == "auto":
        port = next((p.device for p in list_ports.comports() if p.vid == 0x303A), None)
        if port is None:
            raise OSError("waiting for an Espressif USB port")
    return serial.Serial(port, 115200, timeout=0.025, write_timeout=0.20)


class Bridge:
    def __init__(self, port, opener=open_port):
        self.port, self.opener = port, opener
        self.events = queue.Queue(maxsize=256)
        self.connected = Event()
        self._stop = Event()
        self._lock = Lock()
        self._pending = None
        self._thread = Thread(target=self._run, daemon=True, name="usb-cdc")

    def start(self):
        self._thread.start()

    def publish(self, frame):
        line = encode(frame)
        with self._lock:
            self._pending = line

    def _pump(self, transport):
        parser = LineReader()
        last_event = time.monotonic()
        while not self._stop.is_set():
            with self._lock:
                outgoing, self._pending = self._pending, None
            if outgoing and transport.write(outgoing) != len(outgoing):
                raise OSError("incomplete USB write")
            for event in parser.feed(transport.read(256)):
                if event["type"] == "event":
                    self.events.put_nowait(event)
                    self.connected.set()
                    last_event = time.monotonic()
            if time.monotonic() - last_event > 4:
                raise OSError("no device heartbeat")

    def _run(self):
        delay = 0.25
        while not self._stop.is_set():
            transport = None
            try:
                transport = self.opener(self.port)
                self._pump(transport)
            except (OSError, ValueError, queue.Full):
                pass
            finally:
                if self.connected.is_set():
                    delay = 0.25
                self.connected.clear()
                if transport is not None:
                    try:
                        transport.close()
                    except OSError:
                        pass
            self._stop.wait(delay)
            delay = min(8, delay * 2)

    def close(self):
        self._stop.set()
        if self._thread.ident is not None:
            self._thread.join(timeout=2)
