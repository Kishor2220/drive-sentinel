"""Bind a bounded set of real images to events without treating receipt as capture."""
from collections import deque
from dataclasses import dataclass
from datetime import datetime, timedelta
from hashlib import sha256
import os
import threading
import time
from uuid import uuid4

from . import replay
from .store import Conflict

CAMERAS = ("driver", "cabin")
# Camera-1 face/PAD work runs synchronously after a receipt. On an inexpensive
# CPU, a subsequent examiner input can arrive more than one second later even
# though the frame was the contemporaneous visual context. Keep the lookup
# bounded at two seconds rather than silently dropping that evidence.
WINDOW_NS = 2_000_000_000
MAX_JPEG = 1_000_000


@dataclass(frozen=True)
class Cal:
    delay_ms: int
    uncertainty_ms: int

    @classmethod
    def env(cls, camera):
        prefix = camera.upper()
        delay = os.environ.get(prefix + "_LATENCY_MS")
        uncertainty = os.environ.get(prefix + "_UNCERTAINTY_MS")
        if delay is None and uncertainty is None:
            return None
        try:
            a, b = int(delay), int(uncertainty)
            if 0 <= a <= 3000 and 1 <= b <= 3000:
                return cls(a,b)
        except (ValueError,TypeError):
            pass
        raise ValueError(f"Set both {prefix}_LATENCY_MS (0–3000) and {prefix}_UNCERTAINTY_MS (1–3000), or unset both.")


def timings(frame, cal):
    stamp = None
    if cal:
        stamp = (datetime.fromisoformat(frame.received_at) - timedelta(milliseconds=cal.delay_ms)).isoformat(timespec="milliseconds")
    return {
        "receipt_at":frame.received_at, "capture_at":stamp,
        "uncertainty_ms":cal.uncertainty_ms if cal else None,
        "time_basis":"calibrated_estimate" if cal else "receipt_only",
        "delay_ms":cal.delay_ms if cal else None,
        "read_ms":frame.read_ms, "frame_seq":frame.seq,
    }


class Evidence:
    def __init__(self, store, calibration=None, clock=None):
        self.store = store
        self.cal = calibration if calibration is not None else {name:Cal.env(name) for name in CAMERAS}
        self.clock = clock or time.monotonic_ns
        self.lock = threading.RLock()
        self.frames = {cam:deque(maxlen=100) for cam in CAMERAS}
        self.pending = {}
        self.replays = {}
        self.replay_start = 0
        self.brief = None
        self.active_zones = set()
        self.segment = None                         # (session id, start monotonic, elapsed base)
        # Wait for delayed receipt when calibration predicts that an in-window exposure arrives later.
        self.grace = WINDOW_NS + 250_000_000 + max((c.delay_ms*1_000_000 for c in self.cal.values() if c),default=0)

    def record(self, frame):
        if len(frame.jpeg) > MAX_JPEG:
            return
        with self.lock:
            if self.segment and frame.received_ns >= self.segment[1]:
                self.frames[frame.camera].append(frame)

    def _incident(self, status, frame):
        trigger = frame.received_ns
        frames = replay.sample([f for f in self.frames["cabin"]
                                if f.received_ns >= self.replay_start], trigger)
        frames.append(frame)
        seq = self.store.record_intervention(status, frames)
        if seq and len(self.replays) < replay.MAX_PENDING:
            self.replays[seq] = trigger

    def _resolve_brief(self, confirmed):
        if self.brief is None:
            return False
        prior, frame = self.brief
        zones = sorted({name for tid, name in prior["brief_tracks"]
                        if (tid, name) not in confirmed})
        if zones:
            self._incident(dict(prior, state="review_required", reason="brief_reach",
                                instructor_zone=False, instructor_zones=[], review_zones=zones,
                                consecutive=2, zone=zones[0]), frame)
        self.brief = None
        return bool(zones)

    def cabin(self, status, frame=None, changed=True):
        """Process every observation, even if the dashboard state is unchanged."""
        with self.lock:
            if not self.segment:
                return False
            current = {(role, zone) for role in ("instructor_zones", "review_zones")
                       for zone in status.get(role, [])}
            # Another wrist may already occupy this zone. Only a continuation
            # of the same track can supersede its pending two-frame review.
            continued = {(t["id"], zone) for t in status.get("tracks", [])
                         if not t["ambiguous"] for zone in t["zones"]}
            brief = self._resolve_brief(continued)
            usable = (frame is not None and frame.camera == "cabin"
                      and frame.received_ns >= self.segment[1] and 0 < len(frame.jpeg) <= MAX_JPEG)
            if current - self.active_zones and usable:
                self._incident(status, frame)
            elif current - self.active_zones and changed:
                self.store.record_intervention(dict(status, image_unavailable=True))
            elif changed or brief:
                self.store.record_intervention(status)
            self.active_zones = current if usable else set()
            if usable and status.get("brief_tracks"):
                self.brief = status, frame
            return brief

    def disconnect(self):
        with self.lock:
            if self.segment:
                self.cabin({"state":"unavailable", "reason":"camera_disconnected"})
                self._finish_replays(self.clock(), True)
            # Keep the pedal matching buffer intact across a brief outage.
            self.replay_start = self.clock()

    def _finish_replays(self, now, force):
        completed = False
        for seq, trigger in list(self.replays.items()):
            if not force and now < trigger + replay.SPAN:
                continue
            frames = replay.sample([f for f in self.frames["cabin"] if f.received_ns <= now],
                                   trigger, after=True)
            if frames:
                self.store.finish_replay(self.segment[0], seq, trigger, frames)
            del self.replays[seq]
            completed = True
        return completed

    def action(self, action):
        with self.lock:
            if action in ("pause","end") and self.segment:
                self._resolve_brief(set())
                self.flush(force=True, cutoff=self.clock())
            result = self.store.transition(action)
            if action in ("start","resume"):
                self.active_zones.clear()
                self.brief = None
                self.segment = (result["session"]["id"],self.store.anchor,self.store.current()["elapsed_ms"])
                self.replay_start = self.segment[1]
                for frames in self.frames.values():
                    frames.clear()
            elif action in ("pause","end"):
                self.segment = None
                for frames in self.frames.values():
                    frames.clear()
            return result

    def pedal(self, key, pressed, source="simulated", occurred_ns=None):
        with self.lock:
            if len(self.pending) >= 128:
                raise Conflict("Too many pending evidence events; retry shortly.")
            now = self.clock() if occurred_ns is None else occurred_ns
            request_id = uuid4().hex
            state = self.store.pedal(key, pressed, occurred_ns=now, evidence_request=request_id, source=source)
            last = state["events"][-1]
            if self.segment and last.get("kind") in ("pedal_pressed","pedal_released") and last.get("payload",{}).get("evidence_request") == request_id:
                self.pending[last["seq"]] = (now, self.segment)
            return state

    def flush(self, force=False, cutoff=None):
        with self.lock:
            now = self.clock() if cutoff is None else cutoff
            completed = self._finish_replays(now, force)
            for seq, (event_ns, segment) in list(self.pending.items()):
                if not force and now < event_ns + self.grace:
                    continue
                session_id, segment_start, base_ms = segment
                links = []
                pictures = {}
                for camera in CAMERAS:
                    cal = self.cal.get(camera)
                    bias_ns = cal.delay_ms*1_000_000 if cal else 0
                    candidates = [(abs(f.received_ns - bias_ns - event_ns),f.received_ns,f.seq,f)
                                  for f in self.frames[camera]
                                  if f.received_ns <= now and f.received_ns - bias_ns >= segment_start
                                  and abs(f.received_ns - bias_ns - event_ns) <= WINDOW_NS]
                    if not candidates:
                        links.append({"camera":camera,"status":"missing","time_basis":"calibrated_estimate" if cal else "receipt_only",
                                      "uncertainty_ms":cal.uncertainty_ms if cal else None})
                        continue
                    frame = min(candidates, key=lambda candidate:candidate[:3])[-1]
                    offset_ms = (frame.received_ns-bias_ns-event_ns)/1e6
                    within = cal is not None and (abs(offset_ms)+cal.uncertainty_ms)*1e6 <= WINDOW_NS
                    links.append({"camera":camera,"status":"matched" if within else "approximate",
                                  **timings(frame,cal), "offset_ms":round(offset_ms,1),
                                  "receipt_session_ms":round(base_ms+(frame.received_ns-segment_start)/1e6,1),
                                  "capture_session_ms":round(base_ms+(frame.received_ns-bias_ns-segment_start)/1e6,1) if cal else None,
                                  "sha256":sha256(frame.jpeg).hexdigest()})
                    pictures[camera] = frame.jpeg
                self.store.save_evidence(session_id,seq,links,pictures)
                del self.pending[seq]
                completed = True
            return completed

    def view_cameras(self, hub):
        state = hub.state()
        for camera, data in state.items():
            frame = hub.get_latest(camera)
            if frame and data.get("status") == "connected":
                data.update(timings(frame,self.cal.get(camera)))
                data["seq"] = frame.seq
        return state
