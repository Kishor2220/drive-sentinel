"""One short-lived, session-bound advisory verification lease for Camera 1."""
from __future__ import annotations
import time


class UnifiedVerification:
    def __init__(self, ttl_s=30, pad_max_age_s=2, clock=time.monotonic):
        self.ttl_s, self.pad_max_age_s, self.clock = float(ttl_s), float(pad_max_age_s), clock
        self._consumed_challenges = {}
        self.reset("not_started")

    def reset(self, reason, *, candidate_id=None, session_id=None):
        self.status = {"state":"not_verified", "fully_verified":False, "advisory":True,
                       "reason":reason, "candidate_id":candidate_id, "session_id":session_id,
                       "challenge_id":None, "track_id":None, "verified_at":None,
                       "expires_in_s":0}
        return self.status

    def update(self, *, identity, liveness, pad, session_id, track_id=None):
        now = self.clock(); candidate = identity.get("candidate_id")
        if not session_id:
            return self.reset("No active session.", candidate_id=candidate)
        if identity.get("state") != "matched" or not identity.get("confirmed"):
            return self.reset("Identity is not currently confirmed.", candidate_id=candidate, session_id=session_id)
        if not candidate or not track_id or identity.get("track_id") != track_id or identity.get("session_id") != session_id:
            return self.reset("Fresh identity evidence is required for this session and driver.")
        stamp = identity.get("observed_at")
        if not isinstance(stamp, (int, float)) or not 0 <= now - stamp <= 5:
            return self.reset("A fresh identity observation is required.")
        if pad.get("state") != "live":
            reason = "Presentation-attack check is unavailable." if pad.get("state") == "unavailable" else "Presentation attack is suspected." if pad.get("state") == "suspected_spoof" else "Presentation-attack result is not yet conclusive."
            return self.reset(reason, candidate_id=candidate, session_id=session_id)
        observed_at = pad.get("observed_at")
        if not isinstance(observed_at, (int, float)) or not 0 <= now - observed_at <= self.pad_max_age_s:
            return self.reset("Presentation-attack evidence is stale; wait for a current driver-camera observation.", candidate_id=candidate, session_id=session_id)
        if liveness.get("state") != "completed":
            return self.reset("A fresh active liveness challenge is required.", candidate_id=candidate, session_id=session_id)
        if liveness.get("session_id") != session_id:
            return self.reset("A fresh active liveness challenge is required for this session.", candidate_id=candidate, session_id=session_id)
        if liveness.get("candidate_id") != candidate or liveness.get("track_id") != track_id:
            return self.reset("A fresh active liveness challenge is required for the tracked driver face.", candidate_id=candidate, session_id=session_id)
        if pad.get("candidate_id") != candidate or pad.get("session_id") != session_id or pad.get("track_id") != track_id:
            return self.reset("Presentation-attack evidence is not bound to the current driver face.", candidate_id=candidate, session_id=session_id)
        completed = liveness.get("completed_at")
        if not liveness.get("challenge_id") or not isinstance(completed, (int, float)) or not 0 <= now - completed < self.ttl_s:
            return self.reset("Verification expired; repeat the active challenge.")
        binding = (candidate, session_id, liveness.get("challenge_id"), track_id)
        if self.status.get("state") == "verified" and (self.status["candidate_id"], self.status["session_id"], self.status["challenge_id"], self.status["track_id"]) == (candidate, session_id, liveness.get("challenge_id"), track_id):
            remaining = self.ttl_s - (now - self.status["verified_at"])
            if remaining > 0:
                self.status["expires_in_s"] = int(remaining)
                return self.status
        self._consumed_challenges = {key: until for key, until in self._consumed_challenges.items() if until > now}
        if binding in self._consumed_challenges:
            return self.reset("Verification expired; a new active liveness challenge is required.", candidate_id=candidate, session_id=session_id)
        self._consumed_challenges[binding] = completed + self.ttl_s
        self.status = {"state":"verified", "fully_verified":True, "advisory":True,
                       "reason":"All Camera 1 advisory checks are current.", "candidate_id":candidate,
                       "session_id":session_id, "challenge_id":liveness.get("challenge_id"),
                       "track_id":track_id, "verified_at":completed, "expires_in_s":int(self.ttl_s - (now-completed))}
        return self.status

    def tick(self):
        if self.status.get("state") == "verified" and self.clock() - self.status["verified_at"] >= self.ttl_s:
            return self.reset("Verification expired; repeat active checks.", candidate_id=self.status.get("candidate_id"), session_id=self.status.get("session_id"))
        return self.status
