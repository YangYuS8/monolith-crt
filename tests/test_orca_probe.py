import json
import subprocess
import threading
from types import SimpleNamespace

import pytest

from companion import orca_probe as probe
from companion.telemetry import Sampler


def response(*agents):
    return json.dumps(
        {
            "result": {
                "worktrees": [
                    {"hostId": "remote", "agents": agents},
                    {"hostId": "local", "agents": agents[:2]},
                    {"hostId": "local", "agents": agents[2:]},
                ]
            }
        }
    )


def agent(kind, ident, state="working"):
    return {"agentType": kind, "state": state, "orcaSessionId": ident}


def test_reads_actual_schema_local_and_distinct():
    data = response(
        agent("codex", "a"),
        agent("antigravity", "b"),
        agent("codex", "a"),
        agent("claude", "c"),
        agent("claude", "d", "done"),
        agent("codex", "e", "waiting"),
    )
    assert dict(probe.parse_workers(data)) == {
        "antigravity": 1,
        "codex": 1,
        "claude": 1,
    }


@pytest.mark.parametrize(
    "error",
    [
        subprocess.TimeoutExpired("orca", 3.5),
        FileNotFoundError(),
        subprocess.CalledProcessError(1, "orca"),
        ValueError(),
    ],
)
def test_fallback_clears_stale_workers(monkeypatch, error):
    def run(cmd, **kwargs):
        assert cmd[1:] == ["worktree", "ps", "--json"]
        assert kwargs["timeout"] == 3.5 and kwargs["check"]
        assert kwargs["creationflags"] == getattr(subprocess, "CREATE_NO_WINDOW", 0)
        if len(calls):
            raise error
        calls.append(1)
        return SimpleNamespace(stdout=response(agent("codex", "a")))

    calls = []
    monkeypatch.setattr(probe.subprocess, "run", run)
    p = probe.OrcaProbe()
    p._poll()
    assert p.snapshot().working == 1 and p.snapshot().updated is not None
    cached = p.snapshot()
    p._poll()
    assert p.snapshot() == cached
    p._poll()
    assert p.snapshot().working == 0 and p.snapshot().updated is None


def test_success_resets_misses_and_cache_expires_between_queries(monkeypatch):
    now = 10.0
    outputs = iter(
        [response(agent("codex", "a")), "bad", response(agent("codex", "b")), "bad"]
    )
    monkeypatch.setattr(probe.time, "monotonic", lambda: now)
    monkeypatch.setattr(
        probe.subprocess, "run", lambda *a, **kw: SimpleNamespace(stdout=next(outputs))
    )
    p = probe.OrcaProbe()
    for now in (10.0, 14.0, 18.0, 22.0):
        p._poll()
        assert p.snapshot().working == 1
    now = 30.0
    assert p.snapshot().updated == 18.0
    now += 0.001
    assert p.snapshot() == probe.ProbeSnapshot()


def test_polling_cadence(monkeypatch):
    p = probe.OrcaProbe(interval=0.01)
    waits = []
    monkeypatch.setattr(p, "_poll", lambda: None)

    def wait(delay):
        waits.append(delay)
        if len(waits) == 2:
            p._stop.set()

    monkeypatch.setattr(p._stop, "wait", wait)
    p._run()
    assert waits == [4.0, 4.0]


def test_sampling_does_not_wait_for_orca_and_respects_priority(monkeypatch):
    gate, entered = threading.Event(), threading.Event()

    def slow(self):
        entered.set()
        gate.wait(2)

    monkeypatch.setattr(probe.OrcaProbe, "_poll", slow)
    monkeypatch.setattr(Sampler, "_scan", lambda self: None)
    sampler = Sampler()
    try:
        assert entered.wait(1)
        assert sampler.sample()["ai_label"] == "IDLE"
        sampler._extras = (None, "busy", "CODEX")
        assert sampler.sample()["ai_label"] == "CODEX"
        updated = probe.time.monotonic()
        sampler.probe._snapshot = probe.ProbeSnapshot(updated, (("codex", 12),))
        assert sampler.sample()["ai_label"] == "ORCA BUSY"
        sampler.probe._snapshot = probe.ProbeSnapshot(updated, (("codex", 2),))
        f = sampler.sample()
        assert (f["ai_label"], f["ai_state"]) == ("ORCA 2 WKR", "busy")
        sampler._extras = (50, "rendering", "BLENDER")
        assert sampler.sample()["ai_label"] == "BLENDER x1"
    finally:
        gate.set()
        sampler.close()


def test_disabled_probe(monkeypatch):
    monkeypatch.setattr(
        probe.OrcaProbe, "start", lambda self: pytest.fail("probe launched")
    )
    sampler = Sampler(orca_probe=False)
    sampler.close()
