"""Local, advisory blink/head-turn challenge state machine.

It intentionally records no frames or biometric templates. The caller supplies
only the current MediaPipe landmark list and retains ownership of camera I/O.
"""
from __future__ import annotations

from collections import deque
import math
import secrets
import time


class LivenessChallenge:
    """Twenty-second, one-response challenge with explicit terminal states."""

    def __init__(self, timeout_s=20, preparation_s=2, *, clock=time.monotonic, chooser=None):
        self.timeout_s = float(timeout_s)
        self.preparation_s = float(preparation_s)
        self.clock, self.chooser = clock, chooser
        self.steps, self.completed_steps = [], 0
        self.challenge = self.challenge_id = self.session_id = self.candidate_id = self.track_id = None
        self.completed_at = None
        self.started = 0.0
        self.state = "not_started"
        self.baseline = None
        self.blink_phase = "await_open"
        self.progress = 0.0
        self.face_detected = self.camera_available = False
        self._samples = deque()

    @staticmethod
    def _distance(a, b):
        return math.hypot(a.x - b.x, a.y - b.y)

    def _eye_aspect_ratio(self, points):
        # Standard Face Mesh eye corners/lids. Normalising by eye width makes
        # this robust to distance from the camera and preview scaling.
        left = (self._distance(points[159], points[145]) + self._distance(points[158], points[153])) / max(2 * self._distance(points[33], points[133]), 1e-6)
        right = (self._distance(points[386], points[374]) + self._distance(points[385], points[380])) / max(2 * self._distance(points[362], points[263]), 1e-6)
        return (left + right) / 2

    def _relative_yaw(self, points):
        # Nose position normalised within the eye corners, rather than an
        # absolute image coordinate. This is a relative turn proxy, not a
        # certified head-pose estimator.
        left, right = points[33], points[263]
        midpoint = (left.x + right.x) / 2
        return (points[1].x - midpoint) / max(abs(right.x - left.x), 1e-6)

    def _elapsed(self, now):
        return max(0.0, now - self.started)

    def _status(self, now=None, detail=None):
        now = self.clock() if now is None else now
        active = self.state in {"preparing", "awaiting_response"}
        remaining = max(0, math.ceil(self.timeout_s - self._elapsed(now))) if active else 0
        fps = 0.0
        if len(self._samples) >= 2:
            fps = (len(self._samples) - 1) / max(self._samples[-1] - self._samples[0], 1e-6)
        stage = ("completed" if self.state == "completed" else "timed_out" if self.state == "timed_out"
                 else "unavailable" if self.state == "unavailable" else self.blink_phase if self.challenge == "blink"
                 else "turning" if self.challenge else None)
        result = {
            "state": self.state,
            "challenge": self.challenge,
            "completed_at": self.completed_at if self.state == "completed" else None,
            "steps": list(self.steps), "step_index": min(len(self.steps), self.completed_steps + 1) if self.steps else 0,
            "challenge_id": self.challenge_id,
            "session_id": self.session_id,
            "candidate_id": self.candidate_id,
            "track_id": self.track_id,
            "challenge_text": "Blink your eyes" if self.challenge == "blink" else "Turn your head" if self.challenge == "turn_head" else None,
            "timeout_s": int(self.timeout_s),
            "remaining_s": remaining,
            "progress": round(self.progress, 2),
            "response_stage": stage,
            "face_detected": self.face_detected,
            "camera_available": self.camera_available,
            "landmark_fps": round(fps, 1),
            "advisory": True,
        }
        if detail:
            result["detail"] = detail
        return result

    def begin(self, now=None, session_id=None, candidate_id=None, track_id=None):
        now = self.clock() if now is None else now
        self.steps = [self.chooser(("blink", "turn_head"))] if self.chooser else secrets.SystemRandom().sample(["blink", "turn_head"], 2)
        self.completed_steps = 0
        self.challenge = self.steps[0]
        self.challenge_id = secrets.token_urlsafe(8)
        self.session_id = session_id
        self.candidate_id, self.track_id = candidate_id, track_id
        self.started = now
        self.state, self.baseline, self.blink_phase = "preparing", None, "await_open"
        self.progress, self.face_detected = 0.0, False
        self._samples.clear()
        return self._status(now)

    def reset(self):
        self.challenge = self.challenge_id = self.session_id = self.candidate_id = self.track_id = self.baseline = None
        self.steps, self.completed_steps = [], 0
        self.started, self.state, self.blink_phase, self.progress = 0.0, "not_started", "await_open", 0.0
        self.face_detected, self.camera_available = False, False
        self._samples.clear()
        return self._status()

    def invalidate(self, detail="Observed driver face changed."):
        """Discard a historical completion when its identity/track is no longer valid."""
        if self.state != "not_started":
            self.state = "not_started"
            self.challenge = self.challenge_id = self.session_id = self.candidate_id = self.track_id = self.baseline = None
            self.steps, self.completed_steps = [], 0
            self.blink_phase, self.progress = "await_open", 0.0
        return self._status(detail=detail)

    def unavailable(self, detail, now=None):
        if self.state in {"preparing", "awaiting_response"}:
            self.state = "unavailable"
        return self._status(now, detail)

    def tick(self, *, camera_available, now=None):
        now = self.clock() if now is None else now
        self.camera_available = bool(camera_available)
        if self.state in {"completed", "timed_out", "unavailable", "not_started"}:
            return self._status(now)
        if self._elapsed(now) >= self.timeout_s:
            self.state = "timed_out"
        elif self.state == "preparing" and self._elapsed(now) >= self.preparation_s:
            self.state = "awaiting_response"
        return self._status(now)

    def observe(self, points, *, camera_available=True, now=None):
        now = self.clock() if now is None else now
        status = self.tick(camera_available=camera_available, now=now)
        if self.state not in {"preparing", "awaiting_response"}:
            return status
        self._samples.append(now)
        while self._samples and now - self._samples[0] > 5:
            self._samples.popleft()
        if not points:
            self.face_detected = False
            return self._status(now)
        try:
            ear, yaw = self._eye_aspect_ratio(points), self._relative_yaw(points)
        except (IndexError, AttributeError, TypeError):
            self.face_detected = False
            return self._status(now, "Face landmarks were incomplete.")
        self.face_detected = True
        if self.baseline is None:
            self.baseline = {"ear": ear, "yaw": yaw}
            return self._status(now)
        if self.state != "awaiting_response":
            return self._status(now)
        if self.challenge == "blink":
            open_threshold, closed_threshold = self.baseline["ear"] * .82, self.baseline["ear"] * .68
            if self.blink_phase == "await_open" and ear >= open_threshold:
                self.blink_phase, self.progress = "await_closed", .25
            elif self.blink_phase == "await_closed" and ear <= closed_threshold:
                self.blink_phase, self.progress = "await_reopen", .7
            elif self.blink_phase == "await_reopen" and ear >= open_threshold:
                self._complete_step(now)
        else:
            change = abs(yaw - self.baseline["yaw"])
            self.progress = min(.95, change / .12)
            if change >= .12: self._complete_step(now)
        return self._status(now)

    def _complete_step(self, now):
        self.completed_steps += 1
        if self.completed_steps >= len(self.steps):
            self.completed_at = now
            self.state, self.progress = "completed", 1.0
            return
        self.challenge, self.baseline, self.blink_phase, self.progress = self.steps[self.completed_steps], None, "await_open", self.completed_steps / len(self.steps)
