"""Advisory challenge-response scoring from real Face Landmarker landmarks."""
from __future__ import annotations
import secrets
import time

class LivenessChallenge:
    def __init__(self, timeout_s=12):
        self.timeout_s = timeout_s; self.challenge = None; self.started = 0.; self.baseline = None
    def begin(self):
        self.challenge = secrets.choice(("blink", "turn_head")); self.started = time.monotonic(); self.baseline = None
        return {"challenge":self.challenge,"timeout_s":self.timeout_s,"advisory":True}
    def observe(self, points):
        if not self.challenge: return {"state":"not_started","advisory":True}
        if time.monotonic() - self.started > self.timeout_s: return {"state":"timed_out","challenge":self.challenge,"advisory":True}
        # MediaPipe face indices: eye lids 159/145 and 386/374; iris/eye centre proxy uses nose 1.
        left = abs(points[159].y - points[145].y); right = abs(points[386].y - points[374].y); eye = (left + right) / 2
        nose = points[1].x
        if self.baseline is None: self.baseline = (eye, nose); return {"state":"awaiting_response","challenge":self.challenge,"advisory":True}
        passed = eye < self.baseline[0] * .55 if self.challenge == "blink" else abs(nose-self.baseline[1]) > .035
        return {"state":"completed" if passed else "awaiting_response","challenge":self.challenge,"passed":passed,"advisory":True}
