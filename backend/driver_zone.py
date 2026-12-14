"""Camera-1 driver region and lightweight face-continuity tracker."""
from __future__ import annotations

import os


def _roi():
    try:
        values = [float(value) for value in os.environ.get("DRIVE_SENTINEL_DRIVER_ROI", "0.10,0.05,0.80,0.90").split(",")]
        if len(values) == 4:
            x, y, w, h = values
            if 0 <= x < x+w <= 1 and 0 <= y < y+h <= 1:
                return tuple(values)
    except ValueError:
        pass
    return (0., 0., 0., 0.)


class DriverFaceTracker:
    """Assigns only one face in a configurable normalized driver zone."""
    def __init__(self, roi=None): self.roi, self._box, self._track = roi or _roi(), None, 0

    @staticmethod
    def _iou(first, second):
        ax, ay, aw, ah = first; bx, by, bw, bh = second
        left, top, right, bottom = max(ax,bx), max(ay,by), min(ax+aw,bx+bw), min(ay+ah,by+bh)
        intersection = max(0,right-left) * max(0,bottom-top)
        return intersection / max(aw*ah + bw*bh - intersection, 1e-6)

    def update(self, boxes, width, height):
        normalized = [(box[0]/width, box[1]/height, box[2]/width, box[3]/height) for box in boxes]
        rx, ry, rw, rh = self.roi
        if rw <= 0 or rh <= 0:
            self.reset()
            return {"state":"invalid_driver_zone","roi":self.roi,"track_id":None,"advisory":True}
        inside = [box for box in normalized if rx <= box[0]+box[2]/2 <= rx+rw and ry <= box[1]+box[3]/2 <= ry+rh]
        if not inside:
            self._box = None
            return {"state":"face_absent", "track_id":None, "roi":self.roi, "faces":len(normalized), "advisory":True}
        if len(normalized) != 1:
            self._box = None
            return {"state":"ambiguous_multiple_faces", "track_id":None, "roi":self.roi, "faces":len(normalized), "advisory":True}
        box = inside[0]
        x, y, w, h = box
        if not (0 <= x < x+w <= 1 and 0 <= y < y+h <= 1):
            self.reset()
            return {"state":"partial_face", "track_id":None, "faces":1, "advisory":True}
        if self._box is None or self._iou(self._box, box) < .25: self._track += 1
        self._box = box
        return {"state":"driver_face", "track_id":"driver-"+str(self._track), "roi":self.roi, "faces":len(normalized),
                "additional_faces":max(0, len(normalized)-1), "box":box, "box_pixels":boxes[normalized.index(box)], "advisory":True}

    def reset(self): self._box = None
