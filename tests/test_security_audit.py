"""Defensive acceptance checks using disposable data and synthetic arrays."""
from pathlib import Path
import json
import tempfile
import unittest
from unittest.mock import patch

import cv2
import numpy as np
from fastapi.testclient import TestClient
from starlette.websockets import WebSocketDisconnect

from backend.app import create_app
from backend.cameras import CameraHub, _MjpegCapture
from backend.driver_zone import DriverFaceTracker
from backend.intervention import ZoneMonitor
from backend.pedals import PedalAdapter
from backend.presentation import PresentationAttackDetector, default_configuration, load_configuration
from backend.verification import UnifiedVerification


class SecurityAuditTests(unittest.TestCase):
    def test_model_tensor_matches_numpy_reference(self):
        frame = np.arange(100*100*3, dtype=np.uint8).reshape(100, 100, 3)
        crop = PresentationAttackDetector._crop(frame, (20, 20, 40, 40), 1)
        expected = cv2.resize(frame[20:61, 20:61], (80, 80)).transpose(2, 0, 1)
        np.testing.assert_array_equal(PresentationAttackDetector._input_blob(crop)[0], expected)

    def test_cache_metadata_cannot_replace_release_pins(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "pad.json"
            path.write_text(json.dumps({"schema":1, "models":[]}))
            self.assertEqual(load_configuration(path), default_configuration())

    def test_partial_face_and_partial_hand_are_uncertain(self):
        self.assertEqual(DriverFaceTracker().update([[-5,20,50,40]],100,100)["state"], "partial_face")
        self.assertEqual(ZoneMonitor(confirmations=1).observe([[]])["state"], "uncertain")

    def test_expiry_and_binding_require_finite_current_times(self):
        now = 100.
        binding = dict(candidate_id="c", track_id="t", session_id="s")
        identity = dict(binding, state="matched", confirmed=True, observed_at=now)
        pad = dict(binding, state="live", observed_at=now)
        challenge = dict(binding, state="completed", completed_at=now, challenge_id="x")
        def verify(i, p, c):
            return UnifiedVerification(clock=lambda:now).update(identity=i, pad=p, liveness=c,
                session_id="s", track_id="t")["fully_verified"]
        self.assertTrue(verify(identity, pad, challenge))
        for change in (dict(track_id="other"), dict(session_id=None), dict(observed_at=94.99)):
            self.assertFalse(verify(identity | change, pad, challenge))
        for stamp in (70., 101., float("nan")):
            self.assertFalse(verify(identity, pad, challenge | dict(completed_at=stamp)))
        self.assertFalse(verify(identity, pad | dict(observed_at=float("nan")), challenge))

    def test_failed_persistence_can_retry_identical_pedal_input(self):
        events = []
        def emit(*args):
            if not events:
                events.append("attempt")
                raise OSError("synthetic write failure")
            events.append(args)
        adapter = PedalAdapter(emit)
        with self.assertRaises(OSError):
            adapter.submit("brake", True)
        self.assertFalse(adapter.states["brake"])
        self.assertTrue(adapter.submit("brake", True))

    def test_http_camera_requires_successful_multipart_response(self):
        with patch("backend.cameras.HTTPConnection") as connection:
            response = connection.return_value.getresponse.return_value
            capture = _MjpegCapture(cv2, "http://192.168.1.2/video")
            response.status = 302
            self.assertFalse(capture.isOpened())
            response.status = 200
            response.getheader.return_value = "text/plain"
            self.assertFalse(capture.isOpened())
            connection.return_value.request.assert_called_once()
            capture.release()

    def test_examiner_login_protects_http_websocket_and_rotates(self):
        with tempfile.TemporaryDirectory() as root:
            def console():
                return TestClient(create_app(root, camera_hub=CameraHub(None,None)), base_url="http://localhost")
            with console() as client:
                self.assertEqual(client.get("/api/state").status_code, 401)
                self.assertEqual(client.post("/api/session/start").status_code, 401)
                with self.assertRaises(WebSocketDisconnect), client.websocket_connect("/ws"):
                    pass
                password = (Path(root)/"examiner-password.txt").read_text()
                self.assertEqual(client.get("/api/state", auth=("examiner",password)).status_code, 200)
                self.assertEqual(client.post("/api/session/start", auth=("examiner",password), headers={"Origin":"https://example.invalid"}).status_code, 403)
                ticket = client.get("/api/ws-ticket", auth=("examiner",password)).json()["ticket"]
                with client.websocket_connect("ws://localhost/ws", subprotocols=["ds-auth",ticket]) as ws:
                    self.assertIsNone(ws.receive_json()["session"])
                with self.assertRaises(WebSocketDisconnect), client.websocket_connect("ws://localhost/ws", subprotocols=["ds-auth",ticket]):
                    pass
            with console() as second:
                self.assertEqual(second.get("/api/state", auth=("examiner",password)).status_code, 401)
