"""Local YuNet/SFace inference with no raw-image retention.

The runtime models are intentionally kept out of the repository.  Their paths
come from the verified model cache populated by ``tools/fetch_models.py``.
"""
from __future__ import annotations

import base64
import os
import time
from dataclasses import dataclass
from pathlib import Path

from tools.fetch_models import default_cache, check_runtime_model


class IdentityError(ValueError):
    pass


@dataclass(frozen=True)
class Observation:
    embedding: list[float]
    quality: dict


class OpenCVIdentity:
    """CPU inference adapter around OpenCV's official YuNet and SFace APIs."""

    def __init__(self, detector_path=None, recognizer_path=None, threshold=.363):
        cache = default_cache()
        self.detector_path = Path(detector_path or os.environ.get("DRIVE_SENTINEL_YUNET") or cache / "face_detection_yunet-2023mar.onnx")
        self.recognizer_path = Path(recognizer_path or os.environ.get("DRIVE_SENTINEL_SFACE") or cache / "face_recognition_sface-2021dec.onnx")
        self.threshold = float(os.environ.get("DRIVE_SENTINEL_FACE_THRESHOLD", threshold))
        if not 0 < self.threshold < 1:
            raise IdentityError("Face threshold must be between zero and one.")
        self._cached_models = None

    def _models(self):
        if not self.detector_path.is_file() or not self.recognizer_path.is_file():
            raise IdentityError("Face models are unavailable. Run tools/fetch_models.py, then configure DRIVE_SENTINEL_YUNET and DRIVE_SENTINEL_SFACE.")
        try:
            import cv2
        except ImportError as exc:
            raise IdentityError("OpenCV is required for local face processing.") from exc
        if self._cached_models is None:
            if not check_runtime_model(self.detector_path, 'face_detection_yunet') or not check_runtime_model(self.recognizer_path, 'face_recognition_sface'):
                raise IdentityError('Identity model checksum failed.')
            self._cached_models = (cv2, cv2.FaceDetectorYN.create(str(self.detector_path), "", (320, 320)), cv2.FaceRecognizerSF.create(str(self.recognizer_path), ""))
        return self._cached_models

    @staticmethod
    def decode(image_b64):
        try:
            import cv2
            import numpy as np
            raw = base64.b64decode(image_b64, validate=True)
            from io import BytesIO
            from PIL import Image
            with Image.open(BytesIO(raw), formats=("JPEG", "PNG")) as header:
                if header.width * header.height > 12_000_000 or len(raw) > 5_000_000:
                    raise ValueError("Image exceeds enrollment limits.")
            image = cv2.imdecode(np.frombuffer(raw, dtype=np.uint8), cv2.IMREAD_COLOR)
        except Exception as exc:
            raise IdentityError("Image must be a valid base64-encoded JPEG or PNG.") from exc
        if image is None or image.size == 0:
            raise IdentityError("Image could not be decoded.")
        return image

    def inspect_jpeg(self, jpeg):
        try:
            import cv2, numpy as np
            image = cv2.imdecode(np.frombuffer(jpeg, dtype=np.uint8), cv2.IMREAD_COLOR)
        except Exception as exc: raise IdentityError("Camera JPEG could not be decoded.") from exc
        if image is None: raise IdentityError("Camera JPEG could not be decoded.")
        cv2, detector, _ = self._models(); h, w = image.shape[:2]; detector.setInputSize((w, h)); _, faces = detector.detect(image)
        return {"image":image, "faces":[] if faces is None else faces, "width":w, "height":h}

    def _observe_image(self, image, faces=None):
        cv2, detector, recognizer = self._models()
        h, w = image.shape[:2]
        if min(h, w) < 112:
            raise IdentityError("Face image is too small; use at least 112 pixels on each side.")
        if faces is None:
            detector.setInputSize((w, h)); _, faces = detector.detect(image)
        count = 0 if faces is None else len(faces)
        if count != 1:
            raise IdentityError("Exactly one face must be visible for enrollment or authentication.")
        face = faces[0]
        brightness = float(image.mean())
        sharpness = float(cv2.Laplacian(cv2.cvtColor(image, cv2.COLOR_BGR2GRAY), cv2.CV_64F).var())
        if brightness < 35 or brightness > 220:
            raise IdentityError("Lighting is unsuitable; use even, moderate lighting.")
        if sharpness < 35:
            raise IdentityError("Image is too blurred; keep the camera steady and refocus.")
        aligned = recognizer.alignCrop(image, face)
        feature = recognizer.feature(aligned).flatten().astype(float).tolist()
        return Observation(feature, {"faces": count, "brightness": round(brightness, 1), "sharpness": round(sharpness, 1),
                                     "box": [round(float(value), 2) for value in face[:4]], "width":w, "height":h})

    def observe(self, image_b64): return self._observe_image(self.decode(image_b64))

    def observe_jpeg(self, jpeg, inspection=None):
        inspection = inspection or self.inspect_jpeg(jpeg)
        return self._observe_image(inspection["image"], inspection["faces"])

    def similarity(self, reference, probe):
        import numpy as np
        a, b = np.asarray(reference, dtype=np.float32), np.asarray(probe, dtype=np.float32)
        if a.shape != b.shape or a.size == 0:
            raise IdentityError("Stored enrollment is invalid.")
        return float((a @ b) / max(float(np.linalg.norm(a) * np.linalg.norm(b)), 1e-12))


class VerificationTracker:
    """Consecutive-result gate for advisory continuous identity checks."""
    def __init__(self, confirmations=3):
        self.confirmations = max(1, int(confirmations))
        self._last = None
        self._count = 0

    def record(self, state):
        if state == self._last:
            self._count += 1
        else:
            self._last, self._count = state, 1
        # Confirmation is a positive identity assertion, not merely a stable
        # classifier output. Repeated uncertainty or mismatch must never look
        # like a confirmed driver.
        return {"state": state, "confirmed": state == "matched" and self._count >= self.confirmations,
                "consecutive": self._count, "required": self.confirmations}

    def reset(self):
        self._last = None
        self._count = 0


class ContinuousIdentity:
    """Bounded-rate local driver checks; all outcomes remain advisory."""
    def __init__(self, store, engine, interval_s=3, confirmations=3):
        self.store, self.engine = store, engine
        self.interval_s, self.confirmations = float(interval_s), max(1, int(confirmations))
        self.tracker = VerificationTracker(self.confirmations)
        self.candidate_id = None
        self.last_at = 0.0
        self.status = {"state":"not_configured", "advisory":True}
        self._last_audit_key = None

    def _record_transition(self, candidate_id=None):
        """Persist meaningful state changes, never every video frame."""
        audit_candidate = candidate_id if candidate_id is not None else self.candidate_id
        key = (audit_candidate, self.status.get("state"), bool(self.status.get("confirmed")))
        if key == self._last_audit_key:
            return
        self._last_audit_key = key
        if audit_candidate:
            self.store.record_identity(audit_candidate, self.status)

    def reset(self, state, *, clear_candidate=False, detail=None, audit_candidate_id=None):
        """Invalidate prior observations after a source or selection change."""
        previous = self.candidate_id
        self.tracker.reset()
        self.last_at = 0.0
        if clear_candidate:
            self.candidate_id = None
        self.status = {"state":state, "candidate_id":self.candidate_id, "confirmed":False,
                       "consecutive":0, "required":self.confirmations, "advisory":True}
        if detail:
            self.status["detail"] = detail
        self._record_transition(audit_candidate_id or previous)
        return self.status

    def select(self, candidate_id):
        if not self.store.enrollment_vectors(candidate_id):
            raise KeyError(candidate_id)
        # Selecting a person always starts with a fresh consecutive-result gate.
        self.candidate_id, self.last_at = candidate_id, 0.0
        self.tracker.reset()
        self.status = {"state":"waiting_for_driver_frame", "candidate_id":candidate_id,
                       "confirmed":False, "consecutive":0, "required":self.confirmations,
                       "advisory":True}
        self._record_transition()
        return self.status

    def driver_unavailable(self):
        if self.candidate_id and self.status.get("state") != "driver_camera_unavailable":
            return self.reset("driver_camera_unavailable", detail="No fresh driver-camera frame is available.")
        return None

    def selected_candidate_deleted(self, candidate_id):
        if self.candidate_id == candidate_id:
            return self.reset("selected_candidate_deleted", clear_candidate=True,
                              detail="The selected candidate was deleted.", audit_candidate_id=candidate_id)
        return None

    def observe_frame(self, frame, inspection=None, track_id=None, session_id=None, *, force=False):
        if frame.camera != "driver" or not self.candidate_id or (not force and time.monotonic() - self.last_at < self.interval_s):
            return None
        self.last_at = time.monotonic()
        try:
            probe = self.engine.observe_jpeg(frame.jpeg, inspection) if hasattr(self.engine, "observe_jpeg") else self.engine.observe(base64.b64encode(frame.jpeg).decode())
            score = max(self.engine.similarity(vector, probe.embedding) for vector in self.store.enrollment_vectors(self.candidate_id))
            state = "matched" if score >= self.engine.threshold else "mismatch"
            self.status = self.tracker.record(state) | {"candidate_id":self.candidate_id, "similarity":round(score,4), "quality":probe.quality, "observed_at":frame.received_ns / 1e9 if hasattr(frame, "received_ns") else self.last_at, "session_id": session_id, "track_id":track_id, "advisory":True}
        except IdentityError as exc:
            self.status = self.tracker.record("uncertain") | {"candidate_id":self.candidate_id, "detail":str(exc), "advisory":True}
        self._record_transition()
        return self.status
