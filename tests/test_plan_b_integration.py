"""Exercise the live callback, session and audit path with synthetic model output."""
import tempfile
import time
import unittest
from types import SimpleNamespace
from unittest.mock import Mock

from backend.app import create_app
from backend.landmarks import LandmarkError
from tests.examiner_client import TestClient
from tests.test_cabin_pose import pose, hand
from tests.test_camera_integration import FixtureHub, make_frame
from tests.test_lighting import solid


class CabinSessionTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.hub = FixtureHub()
        app = create_app(tmp.name, serve_ui=False, camera_hub=self.hub)
        self.client = self.enterContext(TestClient(app))
        self.model = app.state.landmarks
        self.model.pose_path = "fixture"
        self.model.driver_side = "left"
        self.model.hands = Mock()
        self.model.cabin_poses = Mock()
        self.seq = 0
        config = {"driver":[.1,.1,.5,.6],
                  "cabin":{"steering":[.3,.4,.4,.7], "gear":[.55,.4,.65,.7]}}
        self.assertEqual(self.client.post("/api/cameras/zones",json=config).status_code,200)
        self.assertEqual(self.client.post("/api/session/start").status_code,200)

    def feed(self, reach=True, dark=False):
        # Space mock receipts across different Windows monotonic ticks.
        time.sleep(.025)
        x = .61 if reach else .70
        self.model.hands.return_value = SimpleNamespace(
            hand_landmarks=[hand(.13),hand(.35),hand(x),hand(.9)])
        self.model.cabin_poses.return_value = [
            pose(.22,[(.13,.55),(.35,.55)]), pose(.78,[(x,.55),(.9,.55)])]
        self.seq += 1
        frame = make_frame("cabin", self.seq, jpeg=solid(0 if dark else 100 + self.seq*5))
        self.hub.latest["cabin"] = frame
        self.hub.callback(frame)
        return self.client.get("/api/state").json()

    def test_four_hands_then_reach_one_audit_entry_and_light_loss(self):
        for _ in range(3):
            normal = self.feed(False)
        self.assertEqual(normal["intervention"]["state"], "clear")
        self.assertEqual(normal["intervention"]["detected_hands"],4)
        for _ in range(2):
            self.assertEqual(self.feed()["intervention"]["state"], "observing")
        for _ in range(3):
            state = self.feed()
            self.assertEqual(state["intervention"]["state"], "suspected_intrusion")
        events = [e["payload"] for e in state["events"] if e["kind"]=="cabin_zone_state_changed"
                  and e["payload"]["state"]=="suspected_intrusion"]
        self.assertEqual(len(events),1)
        self.assertEqual(events[0]["instructor_zones"],["gear"])
        self.assertEqual(events[0]["zone"],"gear")
        self.assertNotIn("tracks",events[0])
        dark = self.feed(dark=True)
        self.assertIsNone(dark["hand_overlay"])
        self.assertEqual(dark["intervention"]["state"],"image_quality_unavailable")
        self.assertEqual(self.feed()["intervention"]["consecutive"],1)

    def test_pose_failure_model_loss_and_session_reset(self):
        for _ in range(3):
            state = self.feed()
        self.assertTrue(state["intervention"]["instructor_zone"])
        self.model.cabin_poses.side_effect = LandmarkError("missing pose")
        state = self.feed()
        self.assertEqual(state["intervention"]["state"],"review_required")
        self.assertFalse(state["intervention"]["instructor_zone"])
        self.assertEqual(state["intervention"]["review_zones"],["gear","steering"])
        self.assertEqual(state["intervention"]["pose_status"],"unavailable")
        self.model.hands.side_effect = LandmarkError("missing hands")
        unavailable = self.feed()
        self.assertIsNone(unavailable["hand_overlay"])
        self.assertEqual(unavailable["intervention"]["state"],"unavailable")
        self.assertTrue(any(e["kind"] == "cabin_zone_state_changed" and
                            e["payload"]["state"] == "unavailable" for e in unavailable["events"]))
        self.model.hands.side_effect = self.model.cabin_poses.side_effect = None
        self.feed()
        self.feed()
        for action in ("pause", "resume"):
            self.assertEqual(self.client.post("/api/session/"+action).status_code,200)
        self.assertEqual(self.feed()["intervention"]["consecutive"],1)
