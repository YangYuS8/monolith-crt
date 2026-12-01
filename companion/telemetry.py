"""Windows load sampling. GPU commands and process scans run off the UI thread."""

import math
import os
import subprocess
import threading
import time
from pathlib import Path

import psutil

from firmware.main import demo_frame


def query_gpu():
    command = [
        "nvidia-smi",
        "--query-gpu=utilization.gpu,memory.used,memory.total,temperature.gpu",
        "--format=csv,noheader,nounits",
    ]
    try:
        result = subprocess.run(
            command,
            capture_output=True,
            text=True,
            check=True,
            timeout=1.5,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )
        values = []
        for row in result.stdout.splitlines():
            utilization, *_ = row.split(",")
            value = float(utilization)
            if math.isfinite(value):
                values.append(max(0.0, min(100.0, value)))
        return max(values, default=None)
    except (OSError, ValueError, subprocess.SubprocessError):
        return None


def detect_activity(processes):
    counts = {}
    for proc in processes:
        try:
            if proc.pid == os.getpid():
                continue
            name = Path(proc.info["name"] or "").stem.lower()
        except (psutil.Error, OSError):
            continue
        # Ignore unrelated executables with a coincidental substring.
        for tool in ("blender", "codex", "orca", "python", "node"):
            if name == tool or name.startswith(tool + "-"):
                counts[tool] = counts.get(tool, 0) + 1
                break
    for tool in ("blender", "codex", "orca", "python", "node"):
        if tool in counts:
            label = tool.upper() + (" x%d" % counts[tool] if counts[tool] > 1 else "")
            return ("rendering" if tool == "blender" else "busy"), label[:10]
    return "idle", "STANDBY"


class Sampler:
    def __init__(self, demo=False):
        self.demo, self.seq = demo, 0
        self._stop = threading.Event()
        self._extras = (None, "idle", "STANDBY")
        self._worker = None
        if not demo:
            psutil.cpu_percent()
            self._counter = psutil.net_io_counters()
            self._time = time.monotonic()
            self._worker = threading.Thread(
                target=self._scan, daemon=True, name="activity-sampler"
            )
            self._worker.start()

    def _scan(self):
        while not self._stop.is_set():
            try:
                activity = detect_activity(psutil.process_iter(["name"]))
            except (psutil.Error, OSError):
                activity = ("idle", "STANDBY")
            self._extras = (query_gpu(), *activity)
            self._stop.wait(1)

    def sample(self):
        seq = self.seq
        self.seq = (seq + 1) % 2147483648
        if self.demo:
            return demo_frame(seq)
        now, counter = time.monotonic(), psutil.net_io_counters()
        seconds = max(now - self._time, 1e-6)
        rx = max(0, counter.bytes_recv - self._counter.bytes_recv)
        tx = max(0, counter.bytes_sent - self._counter.bytes_sent)
        self._time, self._counter = now, counter
        gpu, state, label = self._extras
        return dict(
            v=1,
            type="telemetry",
            seq=seq,
            cpu=psutil.cpu_percent(),
            ram=psutil.virtual_memory().percent,
            gpu=gpu,
            net_rx=int(rx / 1024 / seconds),
            net_tx=int(tx / 1024 / seconds),
            ai_state=state,
            ai_label=label,
            mute_req=None,
        )

    def close(self):
        self._stop.set()
        if self._worker:
            self._worker.join(timeout=2)
