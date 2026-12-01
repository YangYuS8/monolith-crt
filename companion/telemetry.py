"""Windows load sampling. GPU commands and process scans run off the UI thread."""

import math
import os
import subprocess
import threading
import time
from pathlib import Path

import psutil

from firmware.main import demo_frame

from .orca_probe import OrcaProbe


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


def detect_activity(processes, gpu=None, blenders=None):
    tools = ("blender", "codex", "python", "node")
    if blenders is None:
        blenders = {}
    counts = {}
    live_blenders = {}
    blender_cpu = 0.0
    for proc in processes:
        try:
            if proc.pid == os.getpid():
                continue
            name = Path(proc.info["name"] or "").stem.lower()
        except (psutil.Error, OSError):
            continue
        # Match the executable or its hyphenated variants (e.g. codex-agent).
        tool = name.partition("-")[0]
        if tool not in tools:
            continue
        counts[tool] = counts.get(tool, 0) + 1
        if tool == "blender":
            # cpu_percent needs two samples on the same Process instance.
            previous = blenders.get(proc.pid)
            if previous == proc:  # psutil identity includes process start time
                proc = previous
            live_blenders[proc.pid] = proc
            try:
                blender_cpu += proc.cpu_percent(interval=None)
            except (psutil.Error, OSError):
                pass
    blenders.clear()
    blenders.update(live_blenders)
    if blender_cpu < 25.0 and (gpu is None or gpu < 25.0):
        counts.pop("blender", None)
    for tool in tools:
        if tool in counts:
            label = tool.upper()
            if counts[tool] > 1:
                counted = f"{label} x{counts[tool]}"
                label = counted if len(counted) <= 10 else label + " 9+"
            return ("rendering" if tool == "blender" else "busy"), label
    return "idle", "IDLE"


class Sampler:
    def __init__(self, demo=False, orca_probe=True):
        self.demo, self.seq = demo, 0
        self._stop = threading.Event()
        self._extras = (None, "idle", "IDLE")
        self._worker = None
        self.probe = OrcaProbe() if orca_probe and not demo else None
        if not demo:
            psutil.cpu_percent()
            self._counter = psutil.net_io_counters()
            self._time = time.monotonic()
            if self.probe:
                self.probe.start()
            self._worker = threading.Thread(
                target=self._scan, daemon=True, name="activity-sampler"
            )
            self._worker.start()

    def _scan(self):
        blenders = {}
        while not self._stop.is_set():
            gpu = query_gpu()
            try:
                activity = detect_activity(psutil.process_iter(["name"]), gpu, blenders)
            except (psutil.Error, OSError):
                activity = ("idle", "IDLE")
            self._extras = (gpu, *activity)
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
        working = self.probe.snapshot().working if self.probe else 0
        if state == "rendering" and label == "BLENDER":
            label = "BLENDER x1"
        elif state != "rendering" and working:
            state = "busy"
            label = f"ORCA {working} WKR" if working < 10 else "ORCA BUSY"
        elif state == "idle":
            label = "IDLE"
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
        if self.probe:
            self.probe.close()
        if self._worker:
            self._worker.join(timeout=2)
