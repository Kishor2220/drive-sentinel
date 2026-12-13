import concurrent.futures
from pathlib import Path
import sqlite3
import tempfile
import unittest
from unittest.mock import patch

from tests.examiner_client import TestClient
from backend.app import create_app
from backend.landmarks import MediaPipeTasks, LandmarkError
from backend.store import Store
from tools.fetch_models import check_runtime_model


class AuditReliabilityTests(unittest.TestCase):
    def test_concurrent_starts_commit_one_session(self):
        with tempfile.TemporaryDirectory() as root, TestClient(create_app(root, serve_ui=False)) as client:
            with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool:
                codes = list(pool.map(lambda _:client.post("/api/session/start").status_code, range(4)))
            self.assertEqual(sorted(codes), [200,409,409,409])
            sid = client.post("/api/session/end").json()["session"]["id"]
            report = client.get(f"/api/report/{sid}").json()
            self.assertEqual([e["kind"] for e in report["events"]], ["session_started","session_ended"])
            self.assertTrue(report["integrity"]["valid"])

    def test_locked_database_leaves_pedal_retryable(self):
        with tempfile.TemporaryDirectory() as root:
            store = Store(root)
            lock = sqlite3.connect(Path(root)/"sessions.sqlite3")
            try:
                sid = store.transition("start")["session"]["id"]
                store.db.execute("PRAGMA busy_timeout=10")
                lock.execute("BEGIN IMMEDIATE")
                with self.assertRaises(sqlite3.OperationalError):
                    store.pedal("clutch",True)
                self.assertFalse(store.pedals["clutch"])
                lock.rollback()
                store.pedal("clutch",True)
                store.transition("end")
                report = store.report(sid)
                self.assertTrue(report["integrity"]["valid"])
                self.assertEqual(report["simulated_pedal_presses"],1)
            finally:
                lock.close()
                store.db.close()

    def test_corrupt_cached_model_stops_before_native_loader(self):
        with tempfile.TemporaryDirectory() as root:
            model = Path(root)/"model"
            model.write_bytes(b"incomplete fixture")
            self.assertFalse(check_runtime_model(model, "face_detection_yunet"))
            with patch.object(MediaPipeTasks,"_api",return_value=(None,None,None)):
                with self.assertRaisesRegex(LandmarkError,"checksum"):
                    MediaPipeTasks(hand_model=model)._load("hand")

    def test_upload_limit_and_validation_errors_do_not_echo_input(self):
        with tempfile.TemporaryDirectory() as root, TestClient(create_app(root, serve_ui=False)) as client:
            response = client.post("/api/candidates", content=b" " * 7_000_001)
            self.assertEqual(response.status_code,413)
            response = client.post("/api/candidates",json={"display_name":{"private":"sample"}})
            self.assertEqual(response.status_code,422)
            self.assertNotIn("private",response.text)
            self.assertEqual(client.get("/api/candidates").json()["candidates"], [])
