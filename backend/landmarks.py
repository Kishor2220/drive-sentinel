"""Local MediaPipe task adapters; no network calls or frame retention."""
from __future__ import annotations

from pathlib import Path
import hashlib
import os
import re
from tools.fetch_models import default_cache, check_runtime_model


class LandmarkError(RuntimeError): pass


class MediaPipeTasks:
    def __init__(self, face_model=None, hand_model=None):
        cache = default_cache()
        self.face_model = Path(face_model or cache / "face_landmarker-1")
        self.hand_model = Path(hand_model or cache / "hand_landmarker-1")
        self._face = self._hand = self._pose = None
        self.pose_path = os.environ.get("DRIVE_SENTINEL_CABIN_POSE_MODEL")
        self.pose_sha256 = os.environ.get("DRIVE_SENTINEL_CABIN_POSE_SHA256", "").lower()
        self.driver_side = os.environ.get("DRIVE_SENTINEL_CABIN_DRIVER_SIDE", "").lower()

    def _api(self):
        try:
            import mediapipe as mp
            from mediapipe.tasks import python
            from mediapipe.tasks.python import vision
            return mp, python, vision
        except ImportError as exc:
            raise LandmarkError("MediaPipe runtime is unavailable; install the pinned dependency.") from exc

    def _load(self, kind):
        mp, python, vision = self._api()
        path = self.face_model if kind == "face" else self.hand_model
        if not path.is_file(): raise LandmarkError(f"Verified {kind} landmark model is unavailable.")
        if getattr(self, "_" + kind) is None and not check_runtime_model(path, kind + "_landmarker"):
            raise LandmarkError("Landmark model checksum failed.")
        if kind == "face" and self._face is None:
            self._face = vision.FaceLandmarker.create_from_options(vision.FaceLandmarkerOptions(
                base_options=python.BaseOptions(model_asset_path=str(path)), running_mode=vision.RunningMode.VIDEO,
                # Camera 1 must surface a second face as an ambiguous driver
                # assignment, not silently discard it before policy can see it.
                output_face_blendshapes=True, num_faces=2))
        if kind == "hand" and self._hand is None:
            self._hand = vision.HandLandmarker.create_from_options(vision.HandLandmarkerOptions(
                base_options=python.BaseOptions(model_asset_path=str(path)), running_mode=vision.RunningMode.VIDEO,
                num_hands=4, min_hand_detection_confidence=.5))
        return self._face if kind == "face" else self._hand

    def close(self):
        for task in (self._face, self._hand, self._pose):
            if task is not None:
                task.close()
        self._face = self._hand = self._pose = None

    def image(self, jpeg):
        import cv2, mediapipe as mp
        import numpy as np
        image = cv2.imdecode(np.frombuffer(jpeg, dtype=np.uint8), cv2.IMREAD_COLOR)
        if image is None: raise LandmarkError("Camera JPEG could not be decoded.")
        return mp.Image(image_format=mp.ImageFormat.SRGB, data=cv2.cvtColor(image, cv2.COLOR_BGR2RGB))

    def face(self, jpeg, timestamp_ms): return self._load("face").detect_for_video(self.image(jpeg), timestamp_ms)
    def hands(self, jpeg, timestamp_ms): return self._load("hand").detect_for_video(self.image(jpeg), timestamp_ms)

    def cabin_poses(self, jpeg, timestamp_ms):
        """Optional local model, integrity pinned by the examiner at provisioning."""
        if not self.pose_path or self.driver_side not in {"left", "right"}:
            raise LandmarkError("Cabin pose model and image-side calibration required.")
        if self._pose is None:
            path = Path(self.pose_path)
            if not path.is_file() or not re.fullmatch(r"[0-9a-f]{64}", self.pose_sha256):
                raise LandmarkError("Cabin pose model or checksum unavailable.")
            if hashlib.sha256(path.read_bytes()).hexdigest() != self.pose_sha256:
                raise LandmarkError("Cabin pose model checksum mismatch.")
            _, python, vision = self._api()
            self._pose = vision.PoseLandmarker.create_from_options(vision.PoseLandmarkerOptions(
                base_options=python.BaseOptions(model_asset_path=str(path)),
                running_mode=vision.RunningMode.VIDEO, num_poses=2,
                min_pose_detection_confidence=.65, min_pose_presence_confidence=.65,
                min_tracking_confidence=.65))
        return self._pose.detect_for_video(self.image(jpeg), timestamp_ms).pose_landmarks
