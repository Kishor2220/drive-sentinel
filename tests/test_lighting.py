"""Synthetic exposure and on-frame policy regression tests; no model accuracy claims."""
from io import BytesIO
import importlib.util
import tempfile
import time
import unittest
from types import SimpleNamespace
from unittest.mock import Mock

import numpy as np
from PIL import Image

from backend import lighting
from backend.app import create_app
from backend.identity import Observation
from tests.examiner_client import TestClient
from tests.test_camera_integration import FixtureHub, make_frame


def jpeg(values):
    output = BytesIO()
    Image.fromarray(np.asarray(values, dtype=np.uint8)).convert("RGB").save(output, format="JPEG", quality=95)
    return output.getvalue()


def solid(value):
    return jpeg(np.full((120, 160), value, dtype=np.uint8))


class LightingTests(unittest.TestCase):
    def test_synthetic_exposure(self):
        for value, state, usable in [(0, "insufficient_light", False), (15, "insufficient_light", False),
                                     (40, "dim", True), (120, "no_extreme_exposure", True),
                                     (215, "bright", True), (250, "overexposed", False)]:
            with self.subTest(value=value):
                result = lighting.assess_jpeg(solid(value))
                self.assertEqual((result["state"], result["usable"]), (state, usable))
        mixed = np.zeros((120,160), dtype=np.uint8)
        mixed[:,80:] = 255
        self.assertEqual(lighting.assess(mixed)["state"], "clipped")

    def test_face_region_shadow_in_otherwise_exposed_frame(self):
        image = np.full((120,160), 150, dtype=np.uint8)
        image[30:90,40:120] = 0
        self.assertTrue(lighting.assess(image)["usable"])
        self.assertEqual(lighting.assess(image, (.25,.25,.5,.5))["state"], "insufficient_light")

    def test_severe_or_normal_image_not_modified(self):
        for value in (0,120,255):
            raw = solid(value)
            self.assertEqual(lighting.enhance_for_replay(raw), raw)

    @unittest.skipUnless(importlib.util.find_spec("cv2"), "OpenCV not installed")
    def test_dim_enhancement_is_bounded_and_separate(self):
        original = solid(40)
        enhanced = lighting.enhance_for_replay(original)
        self.assertNotEqual(enhanced, original)
        self.assertGreater(lighting.assess_jpeg(enhanced)["median_luma"], 40)
        with Image.open(BytesIO(enhanced)) as image:
            self.assertEqual(image.size, (160,120))
        self.assertEqual(lighting.assess_jpeg(original)["median_luma"], 40)


class LightingIntegrationTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.hub = FixtureHub()
        self.engine = Mock(threshold=.5)
        self.engine.inspect_jpeg.return_value = {"faces":[[40,30,80,60]], "width":160, "height":120}
        self.engine.observe.return_value = Observation([1.,0.], {"faces":1})
        self.engine.observe_jpeg.return_value = Observation([1.,0.], {"faces":1})
        self.engine.similarity.return_value = 1.

    def feed(self, camera, seq, data):
        previous = self.hub.latest.get(camera)
        # Python 3.11 on Windows can report identical monotonic ticks for
        # immediately adjacent fixture calls. Wait for a distinct receipt,
        # preserving the real guard rather than bypassing its order check.
        deadline = time.perf_counter() + 1
        while previous is not None and time.monotonic_ns() <= previous.received_ns:
            if time.perf_counter() > deadline:
                self.fail("Fixture clock did not advance.")
            time.sleep(.002)
        frame = make_frame(camera, seq, jpeg=data)
        self.hub.latest[camera] = frame
        self.hub.callback(frame)
        return frame

    def seed_verified_driver(self, app):
        verification = app.state.verification
        with app.state.camera_security_lock:
            verification.status = {**verification.status, "state":"verified", "fully_verified":True,
                                   "verified_at":verification.clock(), "expires_in_s":int(verification.ttl_s)}

    def test_driver_verification_tick_allows_cabin_disconnect_audit(self):
        app = create_app(self.temp.name, serve_ui=False, camera_hub=self.hub, identity_engine=self.engine)
        with TestClient(app) as client:
            app.state.landmarks.pose_path = None
            app.state.landmarks.hands = Mock(return_value=SimpleNamespace(hand_landmarks=[]))
            self.assertEqual(client.post("/api/session/start").status_code, 200)
            self.feed("cabin", 1, solid(120))
            with app.state.camera_security_lock:
                self.seed_verified_driver(app)
                # Exercise the shared worker's tick before another frame can reset verification.
                self.assertTrue(app.state.verification.tick()["fully_verified"])
                del self.hub.latest["cabin"]
            deadline = time.monotonic() + 3
            while app.state.cabin_seen and time.monotonic() < deadline:
                time.sleep(.025)
            self.assertFalse(app.state.flush_task.done())
            events = client.get("/api/state").json()["events"]
            self.assertEqual(sum(e["kind"] == "cabin_zone_state_changed" and
                                 e["payload"].get("reason") == "camera_disconnected"
                                 for e in events), 1)

    def test_dark_driver_revokes_prior_positive_and_preserves_raw(self):
        app = create_app(self.temp.name, serve_ui=False, camera_hub=self.hub, identity_engine=self.engine)
        with TestClient(app) as client:
            candidate = client.post("/api/candidates",json={"display_name":"Fixture","consent":True,"image_base64":"fixture"}).json()["candidate"]["id"]
            client.post("/api/identity/select/"+candidate)
            client.post("/api/session/start")
            app.state.identity_monitor.interval_s = 0
            for seq, value in enumerate((100,110,120), 1):
                self.feed("driver", seq, solid(value))
            self.assertTrue(app.state.identity_monitor.status["confirmed"])
            app.state.liveness.state = "completed"
            self.seed_verified_driver(app)
            raw = solid(0)
            self.feed("driver", 4, raw)
            state = client.get("/api/state").json()
            self.assertEqual(state["lighting"]["driver"]["state"], "insufficient_light")
            self.assertEqual(state["identity"]["state"], "image_quality_unavailable")
            self.assertFalse(state["identity"]["confirmed"])
            self.assertFalse(state["verification"]["fully_verified"])
            self.assertEqual(state["liveness"]["state"], "not_started")
            self.assertEqual(self.engine.inspect_jpeg.call_count, 3)
            self.assertEqual(client.get("/api/cameras/driver/frame").content, raw)
            self.assertEqual(app.state.evidence.frames["driver"][-1].jpeg, raw)
            self.feed("driver", 5, solid(130))
            state = client.get("/api/state").json()
            self.assertFalse(state["identity"]["confirmed"])
            self.assertEqual(state["identity"]["consecutive"], 1)

    def test_bad_face_region_blocks_identity_even_with_bright_background(self):
        app = create_app(self.temp.name, serve_ui=False, camera_hub=self.hub, identity_engine=self.engine)
        with TestClient(app) as client:
            candidate = client.post("/api/candidates",json={"display_name":"Fixture","consent":True,"image_base64":"fixture"}).json()["candidate"]["id"]
            client.post("/api/identity/select/"+candidate)
            image = np.full((120,160), 150, dtype=np.uint8)
            image[30:90,40:120] = 0
            self.feed("driver", 1, jpeg(image))
            state = client.get("/api/state").json()
            self.assertEqual(state["lighting"]["driver"]["scope"], "face")
            self.assertFalse(state["lighting"]["driver"]["usable"])
            self.engine.observe_jpeg.assert_not_called()

    def test_dark_cabin_resets_overlay_and_count_is_unknown(self):
        app = create_app(self.temp.name, serve_ui=False, camera_hub=self.hub, identity_engine=self.engine)
        with TestClient(app) as client:
            app.state.landmarks.pose_path = None
            app.state.landmarks.hands = Mock(return_value=SimpleNamespace(hand_landmarks=[]))
            client.post("/api/session/start")
            self.feed("cabin", 1, solid(120))
            self.assertEqual(client.get("/api/state").json()["intervention"]["detected_hands"], 0)
            self.feed("cabin", 2, solid(250))
            state = client.get("/api/state").json()
            self.assertEqual(state["intervention"]["state"], "image_quality_unavailable")
            self.assertIsNone(state["intervention"]["detected_hands"])
            self.assertIsNone(state["hand_overlay"])
            self.assertEqual(state["lighting"]["cabin"]["state"], "overexposed")
            app.state.landmarks.hands.assert_called_once()
            self.assertTrue(any(event["kind"]=="cabin_zone_state_changed" and
                                event["payload"]["state"]=="image_quality_unavailable" for event in state["events"]))
            self.hub.latest.clear()
            self.assertEqual(client.get("/api/state").json()["lighting"]["cabin"]["state"], "unavailable")


if __name__ == "__main__":
    unittest.main()
