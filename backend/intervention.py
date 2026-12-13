"""Conservative, local Cabin-camera hand-zone monitoring.

Zones are normalized image rectangles. They describe an examiner-configured
monitoring region, not a conclusion about intent or ownership.
"""
from __future__ import annotations

DEFAULT_ZONES = {"steering": (.35, .25, .65, .85)}


class ZoneMonitor:
    def __init__(self, zones=None, confirmations=3):
        source = zones or DEFAULT_ZONES
        self.zones = {str(name): self._validate(zone) for name, zone in source.items()}
        self.confirmations = max(1, int(confirmations))
        self.counts = {name: 0 for name in self.zones}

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

    def observe(self, hands):
        if any(len(hand) != 21 or any(not (0 <= p.x <= 1 and 0 <= p.y <= 1) for p in hand) for hand in hands):
            self.counts = dict.fromkeys(self.zones, 0)
            return {"state":"uncertain", "detected_hands":len(hands), "zone":None, "consecutive":0,
                    "ownership":"uncertain", "advisory":True, "detail":"Incomplete hand landmarks."}
        hits = {name: any(self._hits(hand, zone) for hand in hands) for name, zone in self.zones.items()}
        for name, hit in hits.items():
            self.counts[name] = self.counts[name] + 1 if hit else 0
        confirmed = [name for name, count in self.counts.items() if count >= self.confirmations]
        active = confirmed[0] if confirmed else next((name for name, hit in hits.items() if hit), None)
        return {"state":"suspected_intrusion" if confirmed else "clear", "detected_hands":len(hands),
                "consecutive":self.counts.get(active, 0), "zone":active, "zone_hits":hits, "zones":self.zones,
                "advisory":True, "ownership":"uncertain" if active else "not_applicable",
                "detail":"Hand landmarks entered a configured cabin monitoring zone; examiner review required." if active else "No configured cabin-zone hand observation."}
