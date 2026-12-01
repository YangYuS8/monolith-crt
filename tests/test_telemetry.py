import os
import subprocess
import time
from types import SimpleNamespace

import pytest

from companion import telemetry
from companion.protocol import encode


def test_live_psutil():
    sampler = telemetry.Sampler()
    try:
        time.sleep(0.05)
        frame = sampler.sample()
        assert 0 <= frame["cpu"] <= 100 and 0 < frame["ram"] <= 100
        assert frame["net_rx"] >= 0 and frame["net_tx"] >= 0
        assert encode(frame)
    finally:
        sampler.close()


def test_gpu_query(monkeypatch):
    def run(command, **kwargs):
        assert (
            command[1]
            == "--query-gpu=utilization.gpu,memory.used,memory.total,temperature.gpu"
        )
        assert 0 < kwargs["timeout"] <= 2
        return SimpleNamespace(stdout="18, 20, 80, 58\n43, 40, 100, 50")

    monkeypatch.setattr(telemetry.subprocess, "run", run)
    assert telemetry.query_gpu() == 43


@pytest.mark.parametrize(
    "error", [FileNotFoundError(), subprocess.TimeoutExpired("nvidia-smi", 1)]
)
def test_gpu_fallback(monkeypatch, error):
    def fail(*args, **kwargs):
        raise error

    monkeypatch.setattr(telemetry.subprocess, "run", fail)
    assert telemetry.query_gpu() is None


def test_bad_gpu_value(monkeypatch):
    monkeypatch.setattr(
        telemetry.subprocess,
        "run",
        lambda *a, **k: SimpleNamespace(stdout="[N/A], 1, 2, 3"),
    )
    assert telemetry.query_gpu() is None


def test_activity_priority_and_self_exclusion():
    def proc(name, pid=-1):
        return SimpleNamespace(
            info={"name": name}, pid=pid, cpu_percent=lambda interval: 0.0
        )

    items = [proc("python.exe", os.getpid()), proc("NotBlender.exe")]
    assert telemetry.detect_activity(items, gpu=100) == ("idle", "IDLE")
    items += [proc("Codex.exe"), proc("codex-agent.exe")]
    assert telemetry.detect_activity(items) == ("busy", "CODEX x2")
    items.append(proc("blender.exe"))
    assert telemetry.detect_activity(items) == ("busy", "CODEX x2")
    assert telemetry.detect_activity(items, gpu=25) == (
        "rendering",
        "BLENDER",
    )


@pytest.mark.parametrize(
    "cpu,gpu,workers,expected",
    [
        (12.4, None, 0, ("idle", "IDLE")),
        (12.4, 24.9, 2, ("busy", "ORCA 2 WKR")),
        (12.5, None, 2, ("rendering", "BLENDER x2")),
        (0, 25.0, 2, ("rendering", "BLENDER x2")),
    ],
)
def test_scan_reuses_processes_for_delta_cpu(monkeypatch, cpu, gpu, workers, expected):
    class Process:
        def __init__(self, pid):
            self.info = {"name": "blender.exe"}
            self.pid = pid
            self.primed = False

        def __eq__(self, other):
            return isinstance(other, Process) and self.pid == other.pid

        def cpu_percent(self, interval):
            assert interval is None
            result = cpu if self.primed else 0
            self.primed = True
            return result

    sampler = telemetry.Sampler(demo=True)
    sampler.demo = False
    sampler._time = time.monotonic()
    sampler._counter = telemetry.psutil.net_io_counters()
    sampler.probe = SimpleNamespace(snapshot=lambda: SimpleNamespace(working=workers))
    monkeypatch.setattr(
        telemetry.psutil, "process_iter", lambda attrs: [Process(-1), Process(-2)]
    )
    monkeypatch.setattr(telemetry, "query_gpu", lambda: gpu)
    passes = iter([False, False, True])
    sampler._stop = SimpleNamespace(
        is_set=lambda: next(passes), wait=lambda delay: None
    )
    sampler._scan()
    frame = sampler.sample()
    assert (frame["ai_state"], frame["ai_label"]) == expected


def test_demo_determinism():
    a, b = telemetry.Sampler(True), telemetry.Sampler(True)
    rows = [a.sample() for _ in range(90)]
    assert rows == [b.sample() for _ in rows]
    assert len({row["cpu"] for row in rows}) > 20
    a.close()
    b.close()


def test_network_rates(monkeypatch):
    sampler = telemetry.Sampler(True)
    sampler.demo = False
    sampler._counter = SimpleNamespace(bytes_recv=100, bytes_sent=5000)
    sampler._time = 10
    monkeypatch.setattr(telemetry.time, "monotonic", lambda: 12)
    monkeypatch.setattr(
        telemetry.psutil,
        "net_io_counters",
        lambda: SimpleNamespace(bytes_recv=4196, bytes_sent=1),
    )
    f = sampler.sample()
    assert (f["net_rx"], f["net_tx"]) == (2, 0)
