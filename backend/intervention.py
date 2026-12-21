"""Camera 2 observations: bounded geometric tracklets, not person identity."""
from __future__ import annotations

from math import hypot

DEFAULT_ZONES = {"steering": (.35, .25, .65, .85)}
MAX_HANDS = 4


class ZoneMonitor:
    def __init__(self, zones=None, confirmations=3, max_step=.12, max_gap_ms=500):
        source = zones or DEFAULT_ZONES
        self.zones = {str(name): self._validate(zone) for name, zone in source.items()}
        self.confirmations = max(1, int(confirmations))
        self.max_step = max_step
        self.max_gap_ms = max_gap_ms
        self._next_id = 1
        self.reset()

    def reset(self):
        self.tracks = {}
        self.counts = dict.fromkeys(self.zones, 0)
        self.last_ms = None

    @staticmethod
    def _validate(zone):
        if not isinstance(zone, (tuple, list)) or len(zone) != 4:
            raise ValueError("A cabin monitoring zone needs four normalized coordinates.")
        x1, y1, x2, y2 = (float(value) for value in zone)
        if not (0 <= x1 < x2 <= 1 and 0 <= y1 < y2 <= 1):
            raise ValueError("Cabin monitoring zones must remain within the camera image.")
        return (x1, y1, x2, y2)

    @staticmethod
    def _hits(hand, zone):
        x1, y1, x2, y2 = zone
        return any(x1 <= point.x <= x2 and y1 <= point.y <= y2 for point in hand)

    @staticmethod
    def _wrist(hand):
        return hand[0].x, hand[0].y

    def observe(self, hands, timestamp_ms=None, roles=None):
        count = len(hands)
        if timestamp_ms is not None and self.last_ms is not None:
            if not 0 < timestamp_ms - self.last_ms <= self.max_gap_ms:
                self.reset()
        self.last_ms = timestamp_ms
        if count > MAX_HANDS or any(len(hand) != 21 or any(
                not (0 <= p.x <= 1 and 0 <= p.y <= 1) for p in hand) for hand in hands):
            self.reset()
            return {"state":"uncertain", "detected_hands":None, "zone":None, "consecutive":0,
                    "ownership":"uncertain", "advisory":True, "tracks":[],
                    "extra_hands":None, "detail":"Incomplete or unsupported hand observations."}
        roles = roles if roles is not None and len(roles) == count else ["uncertain"] * count
        wrists = [self._wrist(hand) for hand in hands]
        candidates = [
            [tid for tid, track in self.tracks.items()
             if hypot(w[0]-track["wrist"][0], w[1]-track["wrist"][1]) <= self.max_step]
            for w in wrists
        ]
        # Only continue mutual, unique geometric matches. Crossing, disappearance
        # and reappearance must not inherit a previous hand's zone confirmation.
        ambiguous = any(len(ids) > 1 for ids in candidates) or any(
            sum(tid in ids for ids in candidates) > 1 for tid in self.tracks)
        current = {}
        output = []
        for i, hand in enumerate(hands):
            ids = candidates[i]
            old_id = ids[0] if len(ids) == 1 and sum(ids[0] in c for c in candidates) == 1 else None
            old = self.tracks.get(old_id, {}) if not ambiguous else {}
            tid = old_id if old else self._next_id
            if not old:
                self._next_id += 1
            hits = {name: self._hits(hand, zone) for name, zone in self.zones.items()}
            counts = {name: old.get("counts", {}).get(name, 0) + 1 if hit else 0
                      for name, hit in hits.items()}
            role = roles[i] if roles[i] in {"driver", "instructor"} and not ambiguous else "uncertain"
            streak = (old.get("role_streak", 0) + 1 if old.get("role") == role else 1) if role != "uncertain" else 0
            stable = role if streak >= self.confirmations else "uncertain"
            current[tid] = {"wrist":wrists[i], "counts":counts, "role":role, "role_streak":streak}
            output.append({"id":tid, "wrist":list(wrists[i]),
                           "zones":[name for name, hit in hits.items() if hit],
                           "seat_association":stable, "ownership":"uncertain"})
        self.tracks = current
        self.counts = {name:max((t["counts"][name] for t in current.values()), default=0)
                       for name in self.zones}
        confirmed = [name for name, n in self.counts.items() if n >= self.confirmations]
        active = confirmed[0] if confirmed else next((n for n, v in self.counts.items() if v), None)
        extra = count > 2
        instructor_zone = any(t["seat_association"] == "instructor" and
                              any(current[t["id"]]["counts"][n] >= self.confirmations for n in t["zones"])
                              for t in output)
        # A clear driver-seat association can suppress generic zone warnings only
        # for that observed hand, never for an unknown or extra hand.
        unresolved_zone = any(t["seat_association"] != "driver" and
                              any(current[t["id"]]["counts"][n] >= self.confirmations for n in t["zones"])
                              for t in output)
        state = "suspected_intrusion" if unresolved_zone or extra else "clear"
        if ambiguous:
            state = "uncertain"
        detail = ("Ambiguous track association; examiner review required." if ambiguous else
                  "Possible instructor-seat hand in zone; examiner review required." if instructor_zone else
                  "More than two visible hands; ownership unconfirmed." if extra else
                  "Hand entered a configured zone; examiner review required." if active else
                  "No configured zone observation; hidden hands cannot be excluded.")
        return {"state":state, "detected_hands":count, "detection_limit":MAX_HANDS,
                "extra_hands":extra, "tracking_ambiguous":ambiguous, "tracks":output,
                "instructor_zone":instructor_zone,
                "seat_counts":{role:sum(t["seat_association"] == role for t in output)
                               for role in ("driver", "instructor", "uncertain")},
                "consecutive":self.counts.get(active, 0), "zone":active,
                "zone_hits":{n:bool(v) for n,v in self.counts.items()}, "zones":self.zones,
                "advisory":True, "ownership":"uncertain" if count else "not_applicable",
                "detail":detail}
