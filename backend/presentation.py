"""Verified, local MiniFASNet presentation-attack detection for Camera 1.

The official MiniVision checkpoints are three-class classifiers whose supplied
demo defines class 1 as real. It does not document separate print/replay labels
for classes 0 and 2, so Drive Sentinel reports their sum as suspected spoof.
"""
from __future__ import annotations

import json
import threading
import time
from collections import deque
from pathlib import Path

from tools.fetch_models import default_cache, sha256_file

SOURCE_REVISION = "b6d5f04ad78778917853b25c778acef6d5626d15"
DEFAULT_MODELS = (
    ("2.7_80x80_MiniFASNetV2.onnx", "070ec0dfd84b73194fdccfed798929ff14a68a5bc4eb97bd08303a113712814f"),
    ("4_0_0_80x80_MiniFASNetV1SE.onnx", "545d9c879aeb650a784afe6954be754925525bb4ccde6a156e860c7f8ab7afb0"),
)


def default_configuration():
    directory = default_cache() / "minifasnet-pad-20200730"
    return {"schema": 1, "source_revision": SOURCE_REVISION, "input": "BGR uint8 -> CHW float32 / 255", "input_size": [80, 80],
            "real_class_index": 1, "spoof_class_indices": [0, 2], "models": [
                {"path": str(directory / name), "sha256": digest, "scale": scale} for (name, digest), scale in zip(DEFAULT_MODELS, (2.7, 4.0))]}


def load_configuration(path: Path | None):
    config = default_configuration()
    if not path or not path.is_file(): return config
    try:
        loaded = json.loads(path.read_text(encoding="utf-8"))
        if isinstance(loaded, dict) and loaded.get("schema") == 1 and isinstance(loaded.get("models"), list) and all("scale" in item for item in loaded["models"]): return loaded
    except (OSError, ValueError): pass
    return config


class PresentationAttackDetector:
    """CPU OpenCV-DNN ensemble with conservative temporal aggregation."""
    def __init__(self, configuration=None, samples=4, threshold=.80, interval_s=.5):
        self.configuration = configuration or default_configuration()
        self.samples, self.threshold, self.interval_s = max(2, int(samples)), float(threshold), float(interval_s)
        self._nets, self._scores = {}, deque(maxlen=self.samples)
        self._last_at, self._last_status = 0.0, None
        self._binding, self._lock = None, threading.RLock()

    def availability(self):
        entries = self.configuration.get("models", [])
        if not entries: return {"state":"unavailable", "model_available":False, "detail":"No PAD model is configured."}
        verified = []
        for entry in entries:
            path, expected = Path(str(entry.get("path", ""))), str(entry.get("sha256", "")).lower()
            if not path.is_file() or len(expected) != 64 or sha256_file(path) != expected:
                return {"state":"unavailable", "model_available":False, "detail":"Verified Camera 1 PAD model is unavailable or checksum-invalid."}
            verified.append(path.name)
        return {"state":"available", "model_available":True, "models":verified, "source_revision":self.configuration.get("source_revision"),
                "class_mapping":"class 1 = real; classes 0 and 2 = spoof (upstream subtype unspecified)"}

    def reset(self):
        with self._lock:
            self._scores.clear(); self._last_at = 0.0; self._last_status = None; self._binding = None

    def unavailable(self, detail):
        self.reset(); self._last_status = self.availability() | {"state":"unavailable", "advisory":True, "temporal_samples":0, "detail":detail}
        return self._last_status

    @staticmethod
    def _crop(image, box, scale):
        x, y, w, h = [int(round(value)) for value in box]
        # Exact upstream CropImage geometry, including independent 2.7x and
        # 4.0x crops for the two ensemble members.
        source_h, source_w = image.shape[:2]; scale = min((source_h - 1) / h, min((source_w - 1) / w, float(scale)))
        new_w, new_h, cx, cy = w * scale, h * scale, x + w / 2, y + h / 2
        left, top, right, bottom = cx-new_w/2, cy-new_h/2, cx+new_w/2, cy+new_h/2
        if left < 0: right -= left; left = 0
        if top < 0: bottom -= top; top = 0
        if right > source_w-1: left -= right-source_w+1; right = source_w-1
        if bottom > source_h-1: top -= bottom-source_h+1; bottom = source_h-1
        left, top, right, bottom = int(left), int(top), int(right), int(bottom)
        crop = image[top:bottom, left:right]
        if crop.size == 0 or min(crop.shape[:2]) < 32: raise ValueError("Driver face crop is too small.")
        return crop

    def observe(self, jpeg, box, *, candidate_id=None, session_id=None, track_id=None):
        binding, now = (candidate_id, session_id, track_id), time.monotonic()
        with self._lock:
            if self._binding is not None and self._binding != binding: self.reset()
            self._binding = binding
            if self._last_status is not None and now - self._last_at < self.interval_s: return self._last_status
            available = self.availability()
            if not available["model_available"]:
                self._last_status = available | {"advisory":True, "temporal_samples":0}; self._last_at = now
                return self._last_status
            if not box: return self.unavailable("A single tracked driver face is required for presentation-attack detection.")
            try:
                import cv2
                import numpy as np
                image = cv2.imdecode(np.frombuffer(jpeg, dtype=np.uint8), cv2.IMREAD_COLOR)
                if image is None: raise ValueError("Camera JPEG could not be decoded.")
                rows = []
                for entry in self.configuration["models"]:
                    crop = self._crop(image, box, entry.get("scale", 1.0))
                    blob = cv2.dnn.blobFromImage(crop, 1 / 255.0, (80, 80), swapRB=False, crop=False)
                    path = str(entry["path"]); net = self._nets.get(path)
                    if net is None: net = self._nets.setdefault(path, cv2.dnn.readNetFromONNX(path))
                    net.setInput(blob); logits = net.forward().reshape(-1).astype(float)
                    if len(logits) != 3: raise ValueError("PAD model must expose exactly three official MiniFASNet logits.")
                    exp = np.exp(logits - max(logits)); rows.append(exp / max(float(exp.sum()), 1e-12))
                probs = np.mean(rows, axis=0); self._scores.append(tuple(float(v) for v in probs))
                mean = [sum(row[index] for row in self._scores) / len(self._scores) for index in range(3)]
                live, spoof = mean[1], mean[0] + mean[2]
                state = "live" if len(self._scores) >= self.samples and live >= self.threshold else ("suspected_spoof" if len(self._scores) >= self.samples and spoof >= self.threshold else "uncertain")
                self._last_status = available | {"state":state, "advisory":True, "temporal_samples":len(self._scores), "live_probability":round(live,4),
                    "spoof_probability":round(spoof,4), "candidate_id":candidate_id, "session_id":session_id, "track_id":track_id,
                    "face_crop":"expanded_driver_face", "observed_at":now}
                self._last_at = now
                return self._last_status
            except Exception as exc: return self.unavailable("Presentation-attack inference unavailable: " + str(exc))
