"""Camera-1-only presentation-attack gate.

The integration deliberately fails closed: a facial match is never promoted to
``fully_verified`` while the local PAD model is unavailable or untrusted.  The
adapter accepts a small CPU ONNX classifier when an approved, checksummed model
is installed in the Drive Sentinel cache.  It retains only aggregate scores.
"""
from __future__ import annotations

import hashlib
import os
import time
from collections import deque
from pathlib import Path

from tools.fetch_models import default_cache, sha256_file


class PresentationAttackDetector:
    """Temporal gate around a local three-class MiniFASNet-compatible ONNX model.

    Class convention is ``[live, print, replay]``.  The model is optional at
    installation time but *not optional to verification*: unavailable is a
    distinct blocking state rather than a successful result.
    """
    def __init__(self, path=None, sha256=None, samples=4, threshold=.80, interval_s=.5):
        self.path = Path(path or os.environ.get("DRIVE_SENTINEL_PAD_MODEL") or default_cache() / "minifasnet-pad.onnx")
        self.expected = (sha256 or os.environ.get("DRIVE_SENTINEL_PAD_SHA256") or "").lower()
        self.samples, self.threshold, self.interval_s = max(2, int(samples)), float(threshold), float(interval_s)
        self._net = None
        self._scores = deque(maxlen=self.samples)
        self._error = None
        self._last_at, self._last_status = 0.0, None

    def availability(self):
        if not self.path.is_file():
            return {"state":"unavailable", "model_available":False,
                    "detail":"Verified Camera 1 presentation-attack model is not installed."}
        if len(self.expected) != 64 or sha256_file(self.path) != self.expected:
            return {"state":"unavailable", "model_available":False,
                    "detail":"Presentation-attack model checksum is missing or invalid."}
        return {"state":"available", "model_available":True,
                "model":self.path.name, "sha256":self.expected}

    def reset(self):
        self._scores.clear(); self._last_at = 0.0; self._last_status = None

    def observe(self, jpeg, box=None):
        now = time.monotonic()
        if self._last_status is not None and now - self._last_at < self.interval_s:
            return self._last_status
        available = self.availability()
        if not available["model_available"]:
            self.reset()
            self._last_status = available | {"advisory":True, "temporal_samples":0}; self._last_at = now
            return self._last_status
        try:
            import cv2
            import numpy as np
            image = cv2.imdecode(np.frombuffer(jpeg, dtype=np.uint8), cv2.IMREAD_COLOR)
            if image is None: raise ValueError("Camera JPEG could not be decoded.")
            if box:
                x,y,w,h = [int(v) for v in box]
                image = image[max(0,y):max(0,y+h), max(0,x):max(0,x+w)]
            if image.size == 0: raise ValueError("Driver face crop is unavailable.")
            if self._net is None: self._net = cv2.dnn.readNetFromONNX(str(self.path))
            blob = cv2.dnn.blobFromImage(image, 1.0, (80,80), swapRB=False, crop=False)
            self._net.setInput(blob); values = self._net.forward().reshape(-1).astype(float)
            if len(values) < 3: raise ValueError("Presentation-attack model does not expose live/print/replay classes.")
            exps = np.exp(values[:3] - max(values[:3])); probs = exps / max(float(exps.sum()), 1e-12)
            self._scores.append((float(probs[0]), float(probs[1]), float(probs[2])))
            mean = [sum(row[i] for row in self._scores)/len(self._scores) for i in range(3)]
            state = "live" if len(self._scores) >= self.samples and mean[0] >= self.threshold else (
                "suspected_spoof" if len(self._scores) >= self.samples and max(mean[1:]) >= self.threshold else "uncertain")
            self._last_status = available | {"state":state, "advisory":True, "temporal_samples":len(self._scores),
                                "live_probability":round(mean[0],4), "print_probability":round(mean[1],4),
                                "replay_probability":round(mean[2],4), "observed_at":now}
            self._last_at = now
            return self._last_status
        except Exception as exc:
            self._error = str(exc); self.reset()
            self._last_status = {"state":"unavailable", "model_available":False, "advisory":True,
                    "temporal_samples":0, "detail":"Presentation-attack inference unavailable: "+self._error}
            self._last_at = now
            return self._last_status
