"""Cache active local Orca sessions without blocking the telemetry sampler."""

import json
import os
import subprocess
import sys
import threading
import time
from collections import Counter
from dataclasses import dataclass


@dataclass(frozen=True)
class ProbeSnapshot:
    updated: float | None = None
    agents: tuple = ()

    @property
    def working(self):
        return sum(count for _, count in self.agents)


def parse_workers(output):
    trees = json.loads(output)["result"]["worktrees"]
    counts = Counter()
    seen = set()
    for tree in trees:
        if tree.get("hostId", "local") != "local":
            continue
        for agent in tree.get("agents", []):
            if agent.get("state") != "working":
                continue
            session = agent.get("orcaSessionId") or agent.get("address")
            if session and session in seen:
                continue
            seen.add(session)
            counts[agent.get("agentType") or "unknown"] += 1
    return tuple(sorted(counts.items()))


class OrcaProbe:
    def __init__(self, interval=4.0):
        self.interval = max(4.0, interval)
        self._lock = threading.Lock()
        self._snapshot = ProbeSnapshot()
        self._failures = 0
        self._stop = threading.Event()
        self._thread = threading.Thread(
            target=self._run, name="orca-probe", daemon=True
        )

    def start(self):
        self._thread.start()

    def snapshot(self):
        with self._lock:
            updated = self._snapshot.updated
            if updated is not None and time.monotonic() - updated > 12.0:
                self._snapshot = ProbeSnapshot()
            return self._snapshot

    def _poll(self):
        # Outside an Orca IDE session, bare 'orca' on Linux is the GNOME screen reader.
        executable = os.environ.get("ORCA_CLI_COMMAND") or (
            "orca-ide" if sys.platform.startswith("linux") else "orca"
        )
        try:
            result = subprocess.run(
                [executable, "worktree", "ps", "--json"],
                capture_output=True,
                text=True,
                encoding="utf-8",
                timeout=3.5,
                check=True,
                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
            )
            snapshot = ProbeSnapshot(time.monotonic(), parse_workers(result.stdout))
        except (
            OSError,
            ValueError,
            KeyError,
            TypeError,
            AttributeError,
            subprocess.SubprocessError,
        ):
            with self._lock:
                self._failures += 1
                if self._failures >= 2:
                    self._snapshot = ProbeSnapshot()
            return
        with self._lock:
            self._failures = 0
            self._snapshot = snapshot

    def _run(self):
        while not self._stop.is_set():
            self._poll()
            self._stop.wait(self.interval)

    def close(self):
        self._stop.set()
        if self._thread.ident is not None:
            self._thread.join(timeout=4)
