"""Launch the desktop console or capture a set of full-resolution faceplates."""

import argparse
import time
from pathlib import Path

from firmware.main import PAGES, Console

from .actions import ActionEngine, DryRunBackend, WindowsActionBackend
from .config import load_config
from .display_renderer import render
from .serial_bridge import Bridge
from .simulator import Simulator, faceplate
from .telemetry import Sampler


def snapshot(directory, state, sampler, actions=None):
    directory.mkdir(parents=True, exist_ok=True)
    # Capture an actual trace; all four pages use the same terminal sample.
    start = time.monotonic()
    for i in range(60):
        if not sampler.demo:
            time.sleep(max(0, start + (i + 1) * 0.125 - time.monotonic()))
        state.sample(sampler.sample())
        render(state)
    state.link = "DEMO" if sampler.demo else "HOST"
    state.fps = 8 if sampler.demo else round(60 / (time.monotonic() - start))
    for index, name in enumerate(PAGES):
        state.page = index
        faceplate(state, actions=actions).save(
            directory / (name.lower() + ".png"), dpi=(254, 254)
        )
    state.remote_mute = True
    faceplate(state, actions=actions).save(directory / "mute.png", dpi=(254, 254))


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", type=Path, help="override companion/config.json")
    parser.add_argument(
        "--enable-actions",
        action="store_true",
        help="enable OS bindings and mirror their input mask over USB",
    )
    parser.add_argument(
        "--no-orca-probe", action="store_true", help="skip Orca session polling"
    )
    parser.add_argument(
        "--demo", action="store_true", help="use repeatable synthetic samples"
    )
    modes = parser.add_mutually_exclusive_group()
    modes.add_argument(
        "--serial",
        metavar="auto|COMx",
        help="stream telemetry and mirror board controls",
    )
    modes.add_argument(
        "--snapshot-dir", type=Path, help="capture four PNGs without opening a window"
    )
    args = parser.parse_args(argv)
    try:
        config = load_config(args.config, enable_actions=args.enable_actions)
    except ValueError as exc:
        parser.error(str(exc))
    backend = DryRunBackend() if args.snapshot_dir else WindowsActionBackend()
    actions = ActionEngine(config, backend)
    state, sampler = Console(), Sampler(args.demo, orca_probe=not args.no_orca_probe)
    bridge = Bridge(args.serial) if args.serial else None
    try:
        if args.snapshot_dir is not None:
            snapshot(args.snapshot_dir, state, sampler, actions)
        else:
            import tkinter as tk

            root = tk.Tk()
            if bridge:
                bridge.start()
            Simulator(root, state, sampler, bridge, actions)
            root.mainloop()
    finally:
        if bridge:
            bridge.close()
        sampler.close()


if __name__ == "__main__":
    main()
