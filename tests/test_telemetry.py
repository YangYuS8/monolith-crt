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
        return SimpleNamespace(info={"name": name}, pid=pid)

    items = [proc("python.exe", os.getpid()), proc("NotBlender.exe")]
    assert telemetry.detect_activity(items) == ("idle", "STANDBY")
    items += [proc("Codex.exe"), proc("codex-agent.exe")]
    assert telemetry.detect_activity(items) == ("busy", "CODEX x2")
    assert telemetry.detect_activity(items + [proc("blender.exe")]) == (
        "rendering",
        "BLENDER",
    )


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
