"""Pure evidence matching; no capture, disk I/O, or device accuracy claims."""
from dataclasses import dataclass
from typing import Literal


@dataclass(frozen=True)
class FrameTime:
    session_id: str
    frame_id: str
    camera: Literal["driver", "cabin"]
    captured_ms: int
    received_ms: int
    time_basis: Literal["mapped_capture", "receipt_only"] = "mapped_capture"


def correlate(session_id: str, elapsed_ms: int, frames: list[FrameTime],
              *, window_ms: int = 250, finalized: bool = False) -> dict:
    """Times must already refer to one laptop session. Receipt-only is never exact evidence."""
    if window_ms < 0:
        raise ValueError("window_ms cannot be negative")
    result = {}
    for camera in ("driver", "cabin"):
        options = [f for f in frames if f.session_id == session_id and f.camera == camera
                   and f.time_basis == "mapped_capture" and abs(f.captured_ms - elapsed_ms) <= window_ms]
        if options:
            f = min(options, key=lambda f: (abs(f.captured_ms - elapsed_ms), f.captured_ms, f.frame_id))
            result[camera] = {"status":"matched", "frame_id":f.frame_id,
                              "offset_ms":f.captured_ms-elapsed_ms,
                              "transport_ms":f.received_ms-f.captured_ms}
        else:
            result[camera] = {"status":"missing" if finalized else "pending"}
    return result
