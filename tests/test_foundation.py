import json
import hashlib
import sqlite3
import tempfile
import unittest
import json
from pathlib import Path

from tests.examiner_client import TestClient

from backend.app import create_app
from backend.identity import ContinuousIdentity, Observation, VerificationTracker
from backend.landmarks import MediaPipeTasks
from backend.liveness import LivenessChallenge
from backend.presentation import PresentationAttackDetector
from backend.verification import UnifiedVerification
from backend.driver_zone import DriverFaceTracker
from backend.intervention import ZoneMonitor
from backend.pedals import PedalAdapter
from backend.postgres_sync import PostgresSync, SyncRejected
from backend.store import Store, canonical, digest
from tools.fetch_models import fetch


class FoundationTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)

    def test_clock_pauses_and_resume_is_monotonic(self):
        n = [1000000]
        store = Store(self.temp.name, clock=lambda: n[0])
        self.addCleanup(store.db.close)
        store.transition("start")
        n[0] += 1234000000
        self.assertEqual(store.transition("pause")["session"]["elapsed_ms"], 1234)
        n[0] += 60000000000
        self.assertEqual(store.state()["session"]["elapsed_ms"], 1234)
        store.transition("resume")
        n[0] += 1000000
        self.assertEqual(store.transition("end")["session"]["elapsed_ms"], 1235)

    def test_candidate_registration_authentication_and_deletion(self):
        class Identity:
            threshold = .8
            def observe(self, value):
                return Observation([1.0, 0.0] if value == "enroll" else [0.9, 0.1], {"faces": 1, "sharpness": 100})
            def similarity(self, a, b):
                return sum(x*y for x, y in zip(a, b))
        with TestClient(create_app(self.temp.name, serve_ui=False, identity_engine=Identity())) as client:
            self.assertEqual(client.post("/api/candidates", json={"display_name":"Asha", "consent":False, "image_base64":"enroll"}).status_code, 422)
            created = client.post("/api/candidates", json={"display_name":"Asha", "consent":True, "image_base64":"enroll"}).json()["candidate"]
            result = client.post(f"/api/candidates/{created['id']}/authenticate", json={"image_base64":"probe"}).json()
            self.assertEqual(result["result"], "authenticated")
            self.assertEqual(client.delete(f"/api/candidates/{created['id']}").status_code, 200)
            self.assertEqual(client.get("/api/candidates").json()["candidates"], [])

    def test_model_manifest_is_pinned_and_checksum_verified(self):
        manifest = json.loads((Path(__file__).parents[1] / "models" / "manifest.json").read_text())
        names = {item["name"] for item in manifest["models"]}
        self.assertTrue({"face_detection_yunet", "face_recognition_sface", "face_landmarker", "hand_landmarker"} <= names)
        for item in manifest["models"]:
            self.assertEqual(len(item["sha256"]), 64)
            self.assertTrue(item["url"].startswith(("https://huggingface.co/opencv/", "https://storage.googleapis.com/mediapipe-models/")))

    def test_model_fetch_promotes_only_verified_complete_file(self):
        root = Path(self.temp.name)
        source = root / "source.onnx"
        source.write_bytes(b"synthetic-model")
        manifest = root / "manifest.json"
        manifest.write_text(json.dumps({"models":[{"name":"model","version":"1","license":"Apache-2.0","url":source.as_uri(),"sha256":hashlib.sha256(source.read_bytes()).hexdigest()}]}))
        cache = root / "cache"
        (cache).mkdir()
        (cache / "model-1.part").write_bytes(b"incomplete")
        self.assertEqual(fetch(manifest, cache), [cache / "model-1"])
        self.assertEqual((cache / "model-1").read_bytes(), b"synthetic-model")
        self.assertFalse((cache / "model-1.part").exists())

    def test_continuous_identity_requires_consecutive_confirmation(self):
        tracker = VerificationTracker(3)
        self.assertFalse(tracker.record("mismatch")["confirmed"])
        self.assertFalse(tracker.record("mismatch")["confirmed"])
        self.assertFalse(tracker.record("uncertain")["confirmed"])
        self.assertFalse(tracker.record("uncertain")["confirmed"])
        self.assertFalse(tracker.record("matched")["confirmed"])
        self.assertFalse(tracker.record("matched")["confirmed"])
        self.assertTrue(tracker.record("matched")["confirmed"])

    def test_continuous_identity_is_local_and_advisory(self):
        class Engine:
            threshold = .8
            def observe(self, image): return Observation([1.0], {"faces":1})
            def similarity(self, a, b): return 1.0
        store = Store(self.temp.name)
        self.addCleanup(store.db.close)
        candidate = store.register_candidate("Asha", True, Observation([1.0], {}))
        monitor = ContinuousIdentity(store, Engine(), interval_s=0, confirmations=1)
        monitor.select(candidate["id"])
        frame = type("Frame", (), {"camera":"driver", "jpeg":b"synthetic"})()
        status = monitor.observe_frame(frame)
        self.assertEqual(status["state"], "matched")
        self.assertTrue(status["advisory"])
        event = store.db.execute("SELECT state,confirmed FROM identity_events ORDER BY rowid DESC LIMIT 1").fetchone()
        self.assertEqual((event["state"], event["confirmed"]), ("matched", 1))

    def test_identity_selection_and_source_loss_clear_confirmation(self):
        class Engine:
            threshold = .8
            def observe(self, image): return Observation([1.0], {"faces":1})
            def similarity(self, a, b): return 1.0
        store = Store(self.temp.name)
        self.addCleanup(store.db.close)
        first = store.register_candidate("Asha", True, Observation([1.], {}))
        second = store.register_candidate("Bina", True, Observation([1.], {}))
        monitor = ContinuousIdentity(store, Engine(), interval_s=0, confirmations=2)
        frame = type("Frame", (), {"camera":"driver", "jpeg":b"synthetic"})()
        monitor.select(first["id"])
        monitor.observe_frame(frame); self.assertFalse(monitor.status["confirmed"])
        monitor.observe_frame(frame); self.assertTrue(monitor.status["confirmed"])
        monitor.select(second["id"])
        self.assertEqual(monitor.status["consecutive"], 0)
        self.assertFalse(monitor.status["confirmed"])
        monitor.driver_unavailable()
        self.assertEqual(monitor.status["state"], "driver_camera_unavailable")
        self.assertFalse(monitor.status["confirmed"])
        monitor.selected_candidate_deleted(second["id"])
        self.assertIsNone(monitor.candidate_id)
        self.assertFalse(monitor.status["confirmed"])

    def test_identity_transitions_are_audited_once_per_change(self):
        class Engine:
            threshold = .8
            def observe(self, image): return Observation([1.0], {})
            def similarity(self, a, b): return 1.0
        store = Store(self.temp.name)
        self.addCleanup(store.db.close)
        session = store.transition("start")["session"]["id"]
        candidate = store.register_candidate("Asha", True, Observation([1.], {}))
        monitor = ContinuousIdentity(store, Engine(), interval_s=0, confirmations=2)
        frame = type("Frame", (), {"camera":"driver", "jpeg":b"synthetic"})()
        monitor.select(candidate["id"])
        monitor.observe_frame(frame)
        monitor.observe_frame(frame)
        monitor.observe_frame(frame)
        monitor.driver_unavailable()
        monitor.driver_unavailable()
        kinds = [event["kind"] for event in store.report(session)["events"]]
        self.assertEqual(kinds.count("identity_state_changed"), 4)
        self.assertEqual(store.report(session)["identity_observations"][-1]["state"], "driver_camera_unavailable")

    def test_identity_selection_endpoint_exposes_fields_and_deletion_clears_it(self):
        class Identity:
            threshold = .8
            def observe(self, value): return Observation([1.], {})
            def similarity(self, a, b): return 1.0
        with TestClient(create_app(self.temp.name, serve_ui=False, identity_engine=Identity())) as client:
            candidate = client.post("/api/candidates", json={"display_name":"Asha", "consent":True, "image_base64":"enroll"}).json()["candidate"]
            selected = client.post(f"/api/identity/select/{candidate['id']}").json()
            self.assertEqual(selected["candidate_id"], candidate["id"])
            self.assertEqual((selected["state"], selected["confirmed"], selected["consecutive"], selected["required"]),
                             ("waiting_for_driver_frame", False, 0, 3))
            unavailable = client.get("/api/state").json()["identity"]
            self.assertEqual(unavailable["state"], "driver_camera_unavailable")
            self.assertFalse(unavailable["confirmed"])
            self.assertEqual(client.delete(f"/api/candidates/{candidate['id']}").status_code, 200)
            deleted = client.get("/api/state").json()["identity"]
            self.assertEqual(deleted["state"], "selected_candidate_deleted")
            self.assertIsNone(deleted["candidate_id"])
            self.assertFalse(deleted["confirmed"])

    def test_identity_audit_is_scoped_to_running_session_report(self):
        store = Store(self.temp.name)
        self.addCleanup(store.db.close)
        session = store.transition("start")["session"]["id"]
        candidate = store.register_candidate("Asha", True, Observation([1.], {}))
        store.record_identity(candidate["id"], {"state":"matched", "confirmed":True, "similarity":.9, "advisory":True})
        store.transition("end")
        self.assertEqual(store.report(session)["identity_observations"][0]["state"], "matched")

    def test_landmark_models_default_to_ignored_verified_cache(self):
        tasks = MediaPipeTasks()
        self.assertEqual(tasks.face_model.name, "face_landmarker-1")
        self.assertEqual(tasks.hand_model.name, "hand_landmarker-1")

    @staticmethod
    def liveness_points(*, closed=False, nose_x=.5):
        point = lambda x, y: type("P", (), {"x":x,"y":y})()
        points = [point(.5, .5) for _ in range(400)]
        points[33], points[133], points[362], points[263] = point(.4,.5), point(.5,.5), point(.5,.5), point(.6,.5)
        upper, lower = (.499, .501) if closed else (.48, .52)
        points[159], points[145], points[158], points[153] = point(.45,upper), point(.45,lower), point(.46,upper), point(.46,lower)
        points[386], points[374], points[385], points[380] = point(.55,upper), point(.55,lower), point(.54,upper), point(.54,lower)
        points[1] = point(nose_x, .55)
        return points

    def test_liveness_blink_requires_open_closed_open_and_persists_completed(self):
        now = [0.]
        check = LivenessChallenge(clock=lambda:now[0], chooser=lambda _: "blink", preparation_s=1)
        self.assertEqual(check.begin()["state"], "preparing")
        check.observe(self.liveness_points())  # establish normalised EAR baseline
        now[0] = 1
        self.assertEqual(check.observe(self.liveness_points())["response_stage"], "await_closed")
        now[0] = 2
        self.assertEqual(check.observe(self.liveness_points(closed=True))["state"], "awaiting_response")
        now[0] = 3
        self.assertEqual(check.observe(self.liveness_points())["state"], "completed")
        self.assertEqual(check.tick(camera_available=True)["response_stage"], "completed")
        now[0] = 30
        self.assertEqual(check.tick(camera_available=False)["state"], "completed")

    def test_liveness_head_turn_uses_relative_landmarks(self):
        now = [0.]
        check = LivenessChallenge(clock=lambda:now[0], chooser=lambda _: "turn_head", preparation_s=0)
        check.begin(); check.observe(self.liveness_points(nose_x=.5))
        now[0] = 1
        result = check.observe(self.liveness_points(nose_x=.46))
        self.assertEqual((result["state"], result["progress"]), ("completed", 1.0))

    def test_default_liveness_uses_two_ordered_steps(self):
        check = LivenessChallenge()
        status = check.begin()
        self.assertEqual((len(status["steps"]), status["step_index"]), (2, 1))
        self.assertEqual(set(status["steps"]), {"blink", "turn_head"})

    def test_driver_zone_rejects_ambiguous_and_retracks_substitution(self):
        tracker = DriverFaceTracker()
        first = tracker.update([[100, 80, 120, 120]], 640, 480)
        self.assertEqual(first["state"], "driver_face")
        self.assertEqual(tracker.update([[100, 80, 120, 120], [350, 80, 100, 100]], 640, 480)["state"], "ambiguous_multiple_faces")
        second = tracker.update([[350, 80, 120, 120]], 640, 480)
        self.assertNotEqual(first["track_id"], second["track_id"])

    def test_liveness_times_out_without_face_or_camera_frames(self):
        now = [0.]
        check = LivenessChallenge(clock=lambda:now[0], chooser=lambda _: "blink", preparation_s=1)
        check.begin()
        now[0] = 1
        missing = check.observe(None, camera_available=True)
        self.assertEqual((missing["state"], missing["face_detected"]), ("awaiting_response", False))
        now[0] = 20
        timed_out = check.tick(camera_available=False)
        self.assertEqual((timed_out["state"], timed_out["camera_available"], timed_out["remaining_s"]), ("timed_out", False, 0))

    def test_liveness_audits_start_and_timeout_in_active_session(self):
        app = create_app(self.temp.name, serve_ui=False)
        with TestClient(app) as client:
            session = client.post("/api/session/start").json()["session"]["id"]
            import time
            binding = {"candidate_id":"test", "track_id":"driver-1", "session_id":session, "observed_at":time.monotonic()}
            app.state.driver_face_status = {"track_id":"driver-1"}
            app.state.identity_monitor.candidate_id = "test"
            app.state.identity_monitor.status = dict(binding, state="matched", confirmed=True)
            app.state.presentation_status = dict(binding, state="live", model_available=True)
            self.assertEqual(client.post("/api/liveness/challenge").json()["state"], "preparing")
            app.state.liveness.state = "completed"
            app.state.update_liveness(app.state.liveness.tick(camera_available=False))
            self.assertEqual(client.post("/api/liveness/challenge").json()["state"], "preparing")
            app.state.liveness.started -= 21
            app.state.update_liveness(app.state.liveness.tick(camera_available=False))
            app.state.identity_monitor.candidate_id = None
            self.assertEqual(client.get("/api/state").json()["liveness"]["state"], "timed_out")
            kinds = [event["kind"] for event in app.state.store.report(session)["events"]]
            self.assertIn("liveness_challenge_started", kinds)
            self.assertIn("liveness_challenge_completed", kinds)
            self.assertIn("liveness_challenge_timed_out", kinds)

    def test_cabin_zone_requires_consecutive_hand_frames(self):
        zone = ZoneMonitor(confirmations=2)
        hand = [type("P", (), {"x":.5,"y":.5})()] * 21
        self.assertEqual(zone.observe([hand])["state"], "clear")
        result = zone.observe([hand])
        self.assertEqual(result["state"], "suspected_intrusion")
        self.assertEqual(result["ownership"], "uncertain")

    def test_cabin_zone_reports_configured_zone_without_claiming_ownership(self):
        zone = ZoneMonitor(zones={"gear": (.70, .40, .95, .95)}, confirmations=1)
        hand = [type("P", (), {"x":.8,"y":.7})()] * 21
        result = zone.observe([hand])
        self.assertEqual((result["state"], result["zone"], result["ownership"]), ("suspected_intrusion", "gear", "uncertain"))
        self.assertTrue(result["advisory"])

    def test_pedal_adapter_debounces_and_preserves_simulated_source(self):
        seen, now = [], [1_000_000_000]
        adapter = PedalAdapter(lambda *event: seen.append(event), debounce_ms=80, clock=lambda:now[0])
        self.assertTrue(adapter.submit("brake", True))
        now[0] += 20_000_000
        self.assertFalse(adapter.submit("brake", False))
        now[0] += 100_000_000
        self.assertTrue(adapter.submit("brake", False))
        self.assertEqual([event[2] for event in seen], ["simulated", "simulated"])

    def test_postgres_sync_is_idempotent_by_event_id(self):
        calls = []
        class Cursor:
            def __enter__(self): return self
            def __exit__(self, *args): pass
            def execute(self, *args): calls.append(args)
            def fetchone(self): return (True,)
        class Conn:
            def __enter__(self): return self
            def __exit__(self, *args): pass
            def cursor(self): return Cursor()
        report = {"session":{"id":"s", "status":"ended"}, "events":[{"seq":1,"hash":"h"}],
                  "integrity":{"valid":True, "signature_valid":True}}
        self.assertEqual(PostgresSync("postgresql://local", connect=lambda _:Conn()).sync_report(report)["events"], 1)
        self.assertEqual(len(calls), 3)

    def test_postgres_sync_rejects_unverified_or_running_reports(self):
        sync = PostgresSync("postgresql://local", connect=lambda _:None)
        with self.assertRaises(SyncRejected):
            sync.sync_report({"session":{"id":"s", "status":"running"}, "events":[], "integrity":{"valid":True, "signature_valid":True}})
        with self.assertRaises(SyncRejected):
            sync.sync_report({"session":{"id":"s", "status":"ended"}, "events":[], "integrity":{"valid":False, "signature_valid":False}})

    def test_http_lifecycle_integrity_and_history(self):
        with TestClient(create_app(self.temp.name, serve_ui=False)) as client:
            self.assertIsNone(client.get("/api/state").json()["session"])
            self.assertEqual(client.get("/api/state").json()["intervention"]["state"], "not_configured")
            self.assertEqual(client.post("/api/liveness/challenge").status_code, 409)
            self.assertEqual(client.post("/api/session/end").status_code, 409)
            self.assertEqual(client.post("/api/session/start", headers={"origin":"https://example.com"}).status_code, 403)
            current = client.post("/api/session/start").json()["session"]
            self.assertEqual(client.post("/api/session/start").status_code, 409)
            self.assertEqual(client.post("/api/pedal", json={"pedal":"brake","pressed":"true"}).status_code, 422)
            event = client.post("/api/pedal", json={"pedal":"brake","pressed":True}).json()["events"][-1]
            self.assertEqual(event["payload"]["source"], "simulated")
            paused = client.post("/api/session/pause").json()
            self.assertFalse(paused["pedals"]["brake"])
            self.assertEqual(client.post("/api/pedal",json={"pedal":"brake","pressed":True}).status_code, 409)
            client.post("/api/session/resume")
            client.post("/api/session/end")
            report = client.get("/api/report/"+current["id"]).json()
            export = client.get("/api/report/"+current["id"]+"/download.json")
            self.assertEqual(export.status_code, 200)
            self.assertEqual(export.json()["session"]["id"], current["id"])
            pdf = client.get("/api/report/"+current["id"]+"/download.pdf")
            self.assertEqual((pdf.status_code, pdf.headers["content-type"], pdf.content[:5]), (200, "application/pdf", b"%PDF-"))
            self.assertEqual(client.post("/api/report/"+current["id"]+"/sync").status_code, 503)
            self.assertTrue(report["integrity"]["valid"])
            self.assertTrue(report["integrity"]["signature_valid"])
            self.assertEqual(report["simulated_pedal_presses"],1)
            self.assertEqual(client.get("/api/state").json()["history"][0]["id"], current["id"])
            self.assertEqual(client.get("/api/history", params={"query":current["id"][:8], "status":"ended"}).json()["sessions"][0]["id"], current["id"])
            health = client.get("/api/health").json()
            self.assertTrue(health["database"]["available"])
        with TestClient(create_app(self.temp.name, serve_ui=False)) as again:
            self.assertTrue(again.get("/api/integrity/"+current["id"]).json()["valid"])

    def test_pad_unavailable_never_becomes_a_live_result(self):
        status = PresentationAttackDetector(configuration={"models":[{"path":str(Path(self.temp.name) / "missing.onnx"), "sha256":"0"*64}]}).observe(b"not-a-jpeg", None)
        self.assertEqual((status["state"], status["model_available"], status["temporal_samples"]), ("unavailable", False, 0))

    def test_unified_verification_requires_same_session_and_fresh_challenge(self):
        now = [0.]
        verify = UnifiedVerification(ttl_s=5, clock=lambda:now[0])
        identity = {"state":"matched", "confirmed":True, "candidate_id":"candidate", "session_id":"one", "track_id":"track", "observed_at":0.}
        pad = {"state":"live", "candidate_id":"candidate", "session_id":"one", "track_id":"track", "observed_at":0.}
        challenge = {"state":"completed", "completed_at":0., "challenge_id":"challenge", "session_id":"one", "candidate_id":"candidate", "track_id":"track"}
        self.assertTrue(verify.update(identity=identity, liveness=challenge, pad=pad, session_id="one", track_id="track")["fully_verified"])
        self.assertFalse(verify.update(identity=identity, liveness=challenge, pad=pad, session_id="two", track_id="track")["fully_verified"])
        self.assertIn("fresh", verify.status["reason"].lower())
        identity["session_id"] = "two"; challenge["session_id"] = "two"; challenge["challenge_id"] = "challenge-two"; pad["session_id"] = "two"
        self.assertTrue(verify.update(identity=identity, liveness=challenge, pad=pad, session_id="two", track_id="track")["fully_verified"])
        now[0] = 6
        self.assertFalse(verify.tick()["fully_verified"])
        identity["observed_at"] = pad["observed_at"] = now[0]
        self.assertFalse(verify.update(identity=identity, liveness=challenge, pad=pad, session_id="two", track_id="track")["fully_verified"])
        self.assertIn("expired", verify.status["reason"].lower())

    def test_unified_verification_rejects_stale_pad_observation(self):
        now = [5.]
        verify = UnifiedVerification(clock=lambda:now[0], pad_max_age_s=2)
        identity = {"state":"matched", "confirmed":True, "candidate_id":"candidate", "session_id":"one", "track_id":"track", "observed_at":0.}
        pad = {"state":"live", "candidate_id":"candidate", "session_id":"one", "track_id":"track", "observed_at":0.}
        challenge = {"state":"completed", "completed_at":0., "challenge_id":"challenge", "session_id":"one", "candidate_id":"candidate", "track_id":"track"}
        status = verify.update(identity=identity, liveness=challenge, pad=pad, session_id="one", track_id="track")
        self.assertFalse(status["fully_verified"])
        self.assertIn("stale", status["reason"].lower())

    def test_websocket_pushes_shared_session_and_simulated_pedal(self):
        app = create_app(self.temp.name, serve_ui=False)
        with TestClient(app) as client:
            with client.websocket_connect("/ws") as ws:
                self.assertIsNone(ws.receive_json()["session"])
                client.post("/api/session/start")
                self.assertEqual(ws.receive_json()["session"]["status"],"running")
                client.post("/api/pedal",json={"pedal":"clutch","pressed":True})
                self.assertTrue(ws.receive_json()["pedals"]["clutch"])
            self.assertFalse(app.state.websocket_listeners)
        self.assertTrue(app.state.flush_task.done())

    def test_reports_altered_or_deleted_events(self):
        store = Store(self.temp.name)
        self.addCleanup(store.db.close)
        id = store.transition("start")["session"]["id"]
        store.pedal("brake",True)
        store.transition("end")
        self.assertTrue(store.report(id)["integrity"]["valid"])
        # Simulate rewriting and rehashing the entire chain; final signature must still fail.
        prev = "0"*64
        with store.db:
            for rec in store.rows(id):
                body=json.loads(rec["body"])
                if body["seq"] == 2:
                    body["payload"]["pedal"]="clutch"
                body["prev_hash"]=prev
                prev=digest(body)
                store.db.execute("UPDATE events SET body=?,hash=? WHERE session_id=? AND seq=?", (canonical(body).decode(),prev,id,rec["seq"]))
        result=store.report(id)["integrity"]
        self.assertFalse(result["valid"])
        self.assertFalse(result["signature_valid"])
        with store.db:
            store.db.execute("DELETE FROM events WHERE session_id=? AND seq=2",(id,))
        self.assertFalse(store.report(id)["integrity"]["valid"])

    def test_crash_recovery_pauses_at_durable_time(self):
        first = Store(self.temp.name)
        id = first.transition("start")["session"]["id"]
        first.pedal("clutch",True)
        first.db.close()
        second = Store(self.temp.name)
        self.addCleanup(second.db.close)
        self.assertEqual(second.state()["session"]["status"],"paused")
        self.assertEqual(second.state()["events"][-1]["kind"],"session_recovered")
        self.assertTrue(second.report(id)["integrity"]["valid"])


if __name__ == "__main__":
    unittest.main()
