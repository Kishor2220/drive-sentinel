"""Camera 2 observations: bounded geometric tracklets, not person identity."""
from __future__ import annotations

from math import hypot

DEFAULT_ZONES = {"steering": (.35, .25, .65, .85)}
MAX_HANDS = 4
DETAILS = {
    "possible_instructor_reach": "Possible instructor-seat reach. Review the observation.",
    "unassigned_hand_in_zone": "Sustained zone entry. Seat unknown, review required.",
    "conflicting_seat_estimates": "Conflicting seat estimates.",
    "ambiguous_tracks": "Overlapping tracks. Seat association uncertain.",
    "no_visible_hands": "No visible hands. A hidden reach cannot be excluded.",
    "zone_entry_pending": "Waiting for consecutive zone observations.",
    "driver_zone_only": "Only driver-associated hands observed in controls.",
    "no_zone_entry": "No visible hand in a configured zone.",
}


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
        # A single seat cannot account for three different wrists.
        invalid_roles = any(roles.count(role) > 2 for role in ("driver", "instructor"))
        if invalid_roles:
            roles = ["uncertain"] * count
        wrists = [self._wrist(hand) for hand in hands]
        candidates = [
            [tid for tid, track in self.tracks.items()
             if hypot(w[0]-track["wrist"][0], w[1]-track["wrist"][1]) <= self.max_step]
            for w in wrists
        ]
        # Only continue mutual, unique geometric matches. Crossing, disappearance
        # and reappearance must not inherit a previous hand's zone confirmation.
        ambiguous = False
        current = {}
        output = []
        brief = set()
        for i, hand in enumerate(hands):
            ids = candidates[i]
            conflict = len(ids) > 1 or any(sum(tid in c for c in candidates) > 1 for tid in ids)
            ambiguous |= conflict
            old_id = ids[0] if ids and not conflict else None
            old = self.tracks.get(old_id, {})
            tid = old_id if old else self._next_id
            if not old:
                self._next_id += 1
            hits = {name: self._hits(hand, zone) for name, zone in self.zones.items()}
            counts = {name: old.get("counts", {}).get(name, 0) + 1 if hit else 0
                      for name, hit in hits.items()}
            role = roles[i] if roles[i] in {"driver", "instructor"} and not conflict else "uncertain"
            streak = (old.get("role_streak", 0) + 1 if old.get("role") == role else 1) if role != "uncertain" else 0
            stable = role if streak >= self.confirmations else "uncertain"
            # A two-frame observation is only a review candidate. Never lower
            # the three-frame threshold for a suspected intervention.
            if role == "instructor" and streak >= 2 and self.confirmations > 2:
                brief.update((tid, name) for name, n in counts.items() if n == 2)
            # A crossing cannot seed the next observation. Preserve independent tracks.
            if not conflict:
                current[tid] = {"wrist":wrists[i], "counts":counts, "role":role, "role_streak":streak}
            output.append({"id":tid, "wrist":list(wrists[i]),
                           "ambiguous":conflict, "zones":[name for name, hit in hits.items() if hit],
                           "seat_association":stable, "ownership":"uncertain"})
        self.tracks = current
        self.counts = {name:max((t["counts"][name] for t in current.values()), default=0)
                       for name in self.zones}
        # Select the zone and duration from the same hand as the alert. A
        # driver's longer steering observation must not hide a reach for gear.
        instructor, review, pending = {}, {}, {}
        for track in output:
            if track["ambiguous"]:
                continue
            role = track["seat_association"]
            if role == "driver":
                continue
            for name in track["zones"]:
                streak = current[track["id"]]["counts"][name]
                target = instructor if role == "instructor" else review
                if streak < self.confirmations:
                    target = pending
                target[name] = max(target.get(name, 0), streak)

        def ordered(group):
            return sorted(group, key=lambda name: (-group[name], name))

        active_counts = instructor or review or pending or self.counts
        active = next((name for name in ordered(active_counts) if active_counts[name]), None)
        if instructor:
            state, reason = "suspected_intrusion", "possible_instructor_reach"
        elif review:
            state, reason = "review_required", "unassigned_hand_in_zone"
        elif invalid_roles or ambiguous or not count:
            state = "uncertain"
            reason = ("conflicting_seat_estimates" if invalid_roles else
                      "ambiguous_tracks" if ambiguous else "no_visible_hands")
        elif pending:
            state, reason = "observing", "zone_entry_pending"
        else:
            state = "clear"
            reason = "driver_zone_only" if active else "no_zone_entry"
        return {
            "state": state, "reason": reason, "detail": DETAILS[reason],
            "detected_hands": count, "detection_limit": MAX_HANDS,
            # Legacy telemetry only. Two occupants may show four hands.
            "extra_hands": count > 2, "tracking_ambiguous": ambiguous,
            "brief_zones": sorted({name for _, name in brief}), "brief_tracks": sorted(brief),
            "tracks": output, "instructor_zone": bool(instructor),
            "instructor_zones": ordered(instructor), "review_zones": ordered(review),
            "seat_counts": {role: sum(t["seat_association"] == role for t in output)
                            for role in ("driver", "instructor", "uncertain")},
            "consecutive": active_counts.get(active, 0), "zone": active,
            "zone_hits": {n: any(n in t["zones"] for t in output) for n in self.zones},
            "zones": self.zones, "advisory": True,
            "ownership": "uncertain" if count else "not_applicable",
        }
