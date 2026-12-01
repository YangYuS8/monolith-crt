"""USB CDC wire codec. Both endpoints use the standalone firmware's parser."""

import json

from firmware.main import LIMIT, LineReader, validate


def encode(frame: dict) -> bytes:
    message = json.dumps(validate(frame), separators=(",", ":"), allow_nan=False)
    data = message.encode("ascii") + b"\n"
    if len(data) > LIMIT:
        raise ValueError("frame exceeds USB line limit")
    return data


__all__ = ["encode", "LIMIT", "LineReader", "validate"]
