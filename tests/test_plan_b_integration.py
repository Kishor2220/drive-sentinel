"""Exercise the live callback, session and audit path with synthetic model output."""
from contextlib import ExitStack
from hashlib import sha256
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
from tools import checkpoints


class CabinSessionTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.hub = FixtureHub()
        app = create_app(tmp.name, serve_ui=False, camera_hub=self.hub)
        self.server = self.enterContext(ExitStack())
        self.client = self.server.enter_context(TestClient(app))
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

    def finish(self):
        sid = self.client.get("/api/state").json()["session"]["id"]
        self.assertEqual(self.client.post("/api/session/end").status_code, 200)
        report = self.client.get("/api/report/" + sid).json()
        self.assertTrue(report["integrity"]["valid"])
        self.assertTrue(report["integrity"]["signature_valid"])
        return sid, report

    def test_demo_buttons_replay_report_and_tampered_jpeg(self):
        self.feed(False)
        for _ in range(3):
            self.feed()
        trigger = self.hub.latest["cabin"].jpeg
        for pressed in (True, False):
            for pedal in ("brake", "clutch"):
                response = self.client.post("/api/pedal", json={"pedal":pedal, "pressed":pressed})
                self.assertEqual(response.status_code, 200)
            time.sleep(.10)
            self.feed()
        sid, report = self.finish()
        self.assertEqual(report["simulated_pedal_presses"], 2)
        pedals = [e for e in report["events"] if e["kind"].startswith("pedal_")]
        self.assertEqual(len(pedals), 4)
        for e in pedals:
            self.assertEqual(e["payload"]["source"], "simulated")
            self.assertFalse(e["payload"].get("automatic"))
        incident, = [e for e in report["events"] if e.get("replay")]
        frames = incident["replay"]
        self.assertLess(frames[0]["offset_ms"], 0)
        self.assertGreater(frames[-1]["offset_ms"], 0)
        zero, = [f for f in frames if f["offset_ms"] == 0]
        self.assertEqual(zero["frame_seq"], 4)
        for frame in frames:
            self.assertEqual(self.client.get(frame["url"]).status_code, 200)
        self.assertEqual(self.client.get(zero["url"]).content, trigger)
        pdf = self.client.get(f"/api/report/{sid}/download.pdf")
        self.assertEqual(pdf.headers["content-type"], "application/pdf")
        for field in (b"zone=gear", b"cabin samples=", b"pedal=brake", b"pedal=clutch",
                      b"source=simulated", b"session_ended"):
            self.assertIn(field, pdf.content)
        store = self.client.app.state.store
        with store.lock, store.db:
            store.db.execute("UPDATE evidence_jpegs SET jpeg=? WHERE jpeg=?", (b"modified", trigger))
        self.assertEqual(self.client.get(zero["url"]).status_code, 404)
        check = self.client.get("/api/report/" + sid).json()["integrity"]
        self.assertFalse(check["evidence_valid"])
        self.assertFalse(check["valid"])

    def test_one_frame_ignored_two_frames_reviewed_once(self):
        self.feed()
        self.feed(False)
        self.feed()
        self.feed()
        saved = self.hub.latest["cabin"].jpeg
        self.feed(False)
        _, report = self.finish()
        event, = [e for e in report["events"] if e.get("replay")]
        self.assertEqual(event["payload"]["state"], "review_required")
        self.assertEqual(event["payload"]["reason"], "brief_reach")
        self.assertFalse(event["payload"]["instructor_zone"])
        image, = [f for f in event["replay"] if not f["offset_ms"]]
        self.assertEqual(self.client.get(image["url"]).content, saved)

    def test_pause_after_second_frame_and_camera_dropout(self):
        self.feed()
        self.feed()
        self.client.post("/api/session/pause")
        self.client.post("/api/session/resume")
        for _ in range(3):
            self.feed()
        del self.hub.latest["cabin"]
        for _ in range(40):
            if not self.client.app.state.cabin_seen:
                break
            time.sleep(.025)
        self.assertFalse(self.client.app.state.cabin_seen)
        for _ in range(3):
            self.feed()
        _, report = self.finish()
        events = [e for e in report["events"] if e.get("replay")]
        self.assertEqual(len(events), 3)
        self.assertEqual([[f["frame_seq"] for f in e["replay"]] for e in events],
                         [[1,2], [3,4,5], [6,7,8]])

    def test_preflight_requires_both_seats_and_fresh_light(self):
        def checks():
            return {item["name"]:item["ok"] for item in self.client.get("/api/readiness").json()["checks"]}
        self.assertFalse(checks()["Seat association"])
        for _ in range(3):
            self.feed(False)
        self.assertTrue(checks()["Seat association"])
        self.assertTrue(checks()["Configured zones"])
        self.client.app.state.zones_confirmed = False
        self.assertFalse(checks()["Configured zones"])
        self.feed(dark=True)
        self.assertFalse(checks()["Lighting"])
        self.assertFalse(checks()["Seat association"])

    def test_dark_first_frame_cannot_leak_across_cabin_reconnect(self):
        state = self.feed(dark=True)
        self.assertEqual(state["intervention"]["state"], "image_quality_unavailable")
        self.model.hands.assert_not_called()
        del self.hub.latest["cabin"]
        deadline = time.monotonic() + 2
        while time.monotonic() < deadline:
            events = self.client.get("/api/state").json()["events"]
            if any(e["payload"].get("reason") == "camera_disconnected" for e in events):
                break
            time.sleep(.025)
        for _ in range(3):
            self.feed()
        _, report = self.finish()
        incident, = [e for e in report["events"] if e.get("replay")]
        self.assertEqual([f["frame_seq"] for f in incident["replay"]], [2, 3, 4])
        self.assertEqual(sum(e["payload"].get("reason") == "camera_disconnected"
                             for e in report["events"]), 1)

    def test_classroom_evidence_survives_restart(self):
        """Use synthetic JPEGs and model output. Reopen the actual SQLite ledger."""
        app = self.client.app
        root = app.state.runtime_folder
        app.state.identity_engine.inspect_jpeg = Mock(return_value={"faces":[], "width":160, "height":120})
        app.state.evidence.cal = {}
        for _ in range(3):
            self.feed(False)
        self.assertEqual(self.client.post("/api/session/pause").status_code, 200)
        self.assertEqual(self.client.post("/api/session/resume").status_code, 200)
        for _ in range(3):
            self.feed()
        trigger = self.hub.latest["cabin"].jpeg
        for i, pedal in enumerate(("brake", "clutch"), 1):
            frame = make_frame("driver", i, jpeg=solid(110 + i*10))
            self.hub.latest["driver"] = frame
            self.hub.callback(frame)
            self.feed(False)
            for down in (True, False):
                response = self.client.post("/api/pedal", json={"pedal":pedal, "pressed":down})
                self.assertEqual(response.status_code, 200)
                self.assertEqual(response.json()["pedals"][pedal], down)
                if down:
                    time.sleep(.12)
        sid, before = self.finish()
        self.server.close()
        manifest = root / "fixture-checkpoint.json"
        fingerprint = checkpoints.export(root, manifest)
        with TestClient(create_app(root, serve_ui=False, camera_hub=FixtureHub())) as reopened:
            path = "/api/report/" + sid
            report = reopened.get(path + "/download.json").json()
            self.assertEqual(report, before)
            self.assertTrue(report["integrity"]["evidence_valid"])
            incident, = [e for e in report["events"] if e.get("replay")]
            self.assertEqual(incident["payload"]["instructor_zones"], ["gear"])
            self.assertTrue(all(f["frame_seq"] > 3 for f in incident["replay"]))
            image, = [f for f in incident["replay"] if f["offset_ms"] == 0]
            self.assertEqual(reopened.get(image["url"]).content, trigger)
            pedals = [e for e in report["events"] if e["kind"] in ("pedal_pressed", "pedal_released")]
            self.assertEqual(len(pedals), 4)
            for event in pedals:
                self.assertEqual(event["payload"]["source"], "simulated")
                self.assertEqual({link["camera"] for link in event["evidence"]}, {"driver", "cabin"})
                for link in event["evidence"]:
                    self.assertEqual(link["status"], "approximate")
                    photo = reopened.get(link["url"])
                    self.assertEqual(photo.status_code, 200)
                    self.assertEqual(sha256(photo.content).hexdigest(), link["sha256"])
            pdf = reopened.get(path + "/download.pdf")
            self.assertEqual(pdf.status_code, 200)
            for field in (sid.encode(), b"Simulated pedal presses 2", b"zone=gear", b"session_ended"):
                self.assertIn(field, pdf.content)
        self.assertEqual(checkpoints.verify(root, manifest, fingerprint), 1)
