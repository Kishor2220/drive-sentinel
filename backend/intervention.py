"""Advisory cabin-zone intrusion logic driven by MediaPipe Hand Landmarker."""
from __future__ import annotations

class ZoneMonitor:
    def __init__(self, zone=(.35,.25,.65,.85), confirmations=3):
        self.zone, self.confirmations, self.count = zone, int(confirmations), 0
    def observe(self, hands):
        x1,y1,x2,y2 = self.zone
        hit = any(x1 <= hand[0].x <= x2 and y1 <= hand[0].y <= y2 for hand in hands)
        self.count = self.count + 1 if hit else 0
        return {"state":"suspected_intrusion" if self.count >= self.confirmations else "clear",
                "detected_hands":len(hands), "consecutive":self.count, "zone":"steering", "advisory":True,
                "ownership":"uncertain" if hit else "not_applicable"}
