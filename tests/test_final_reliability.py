import errno
import json
import os
from pathlib import Path
import sqlite3
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch
import cv2
import numpy as np
from cryptography.exceptions import InvalidSignature
from fastapi.testclient import TestClient

from backend.app import create_app
from backend.cameras import CameraHub
from backend.evidence import Evidence
from backend.frame_guard import FrameGuard
from backend.privacy import protect, unprotect, PREFIX
from backend.store import Store
from tests.examiner_client import TestClient as Examiner
from tests.test_camera_integration import make_frame
from tools.checkpoints import export, verify
from tools.evaluate import evaluate


class FinalReliabilityTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.manifest = self.root/"retained.json"

    def ended(self, root):
        store = Store(root)
        try:
            sid = store.transition("start")["session"]["id"]
            store.transition("end")
            return sid
        finally:
            store.db.close()

    def test_external_anchor_survives_missing_key_detects_substitution_and_missing_sessions(self):
        root = self.root/"one"
        sid = self.ended(root)
        self.ended(root)
        pin = export(root,self.manifest)
        with self.assertRaises(FileExistsError):
            export(root,self.manifest)
        (root/"checkpoint-key.pem").unlink()
        self.assertEqual(verify(root,self.manifest,pin),2)
        with self.assertRaises(RuntimeError):
            Store(root)
        with self.assertRaises(ValueError):
            verify(root,self.manifest,"0"*64)
        other = self.root/"other"
        self.ended(other)
        with self.assertRaises(KeyError):
            verify(other,self.manifest,pin)
        with sqlite3.connect(root/"sessions.sqlite3") as db:
            db.execute("DELETE FROM events WHERE session_id=? AND seq=2",(sid,))
        db.close()
        with self.assertRaises(ValueError):
            verify(root,self.manifest,pin)

    def test_altered_manifest_and_record(self):
        sid = self.ended(self.root)
        pin = export(self.root,self.manifest)
        data = json.loads(self.manifest.read_bytes())
        data["body"]["sessions"][0]["seq"] += 1
        altered = self.root/"bad.json"
        altered.write_text(json.dumps(data))
        with self.assertRaises(InvalidSignature):
            verify(self.root,altered,pin)
        with sqlite3.connect(self.root/"sessions.sqlite3") as db:
            db.execute("UPDATE events SET hash='bad' WHERE session_id=? AND seq=1",(sid,))
        db.close()
        with self.assertRaises(ValueError):
            verify(self.root,self.manifest,pin)

    def test_interrupted_writer_recovers_without_inventing_frames(self):
        code = ("import os,sys; from backend.store import Store; from backend.evidence import Evidence; "
                "s=Store(sys.argv[1]); e=Evidence(s); e.action('start'); e.pedal('brake',True); "
                "s.db.execute('BEGIN IMMEDIATE'); s.db.execute('DELETE FROM events'); os._exit(23)")
        self.assertEqual(subprocess.run([sys.executable,"-c",code,str(self.root)]).returncode,23)
        s = Store(self.root)
        try:
            self.assertEqual(s.current()["status"],"paused")
            sid = s.transition("end")["session"]["id"]
            report = s.report(sid)
            self.assertTrue(report["integrity"]["valid"])
            event = next(e for e in report["events"] if e["kind"]=="pedal_pressed")
            self.assertEqual([l["status"] for l in event["evidence"]],["missing","missing"])
        finally:
            s.db.close()

    def test_full_or_readonly_evidence_write_remains_retryable(self):
        s = Store(self.root)
        try:
            evidence = Evidence(s)
            sid = evidence.action("start")["session"]["id"]
            evidence.pedal("clutch",True)
            for code in (errno.ENOSPC,errno.EROFS):
                with patch.object(s,"save_evidence",side_effect=OSError(code,"fixture")):
                    with self.assertRaises(OSError):
                        evidence.action("end")
                self.assertEqual(len(evidence.pending),1)
                self.assertEqual(s.current()["status"],"running")
            evidence.action("end")
            self.assertTrue(s.report(sid)["integrity"]["valid"])
        finally:
            s.db.close()

    def test_corruption_and_failed_report_are_diagnostic(self):
        with Examiner(create_app(self.root,serve_ui=False)) as c:
            with patch.object(c.app.state.store,"report",side_effect=sqlite3.DatabaseError("private info")):
                response = c.get("/api/report/demo")
            self.assertEqual(response.status_code,503)
            self.assertNotIn("private info",response.text)
            checks=c.get("/api/readiness").json()
            self.assertFalse(checks["ready"])
            self.assertFalse(next(i["ok"] for i in checks["checks"] if i["name"]=="SQLite"))
        (self.root/"sessions.sqlite3").write_bytes(b"corrupted disposable database")
        with self.assertRaises(sqlite3.DatabaseError):
            Store(self.root)

    def test_camera_repetition_order_and_sustained_perceptual_similarity(self):
        guard=FrameGuard()
        frame=np.full((64,64,3),100,np.uint8)
        _, jpg=cv2.imencode(".jpg",frame)
        def submit(seq,ns,packet,now=None):
            guard.accept(make_frame("driver",seq,ns,jpeg=packet),ns if now is None else now)
        submit(1,1,jpg.tobytes())
        with self.assertRaises(ValueError):
            submit(1,2,jpg.tobytes())
        for seq in (2,3):
            submit(seq,seq*1_000_000_000-10,jpg.tobytes()+bytes([seq]))
        with self.assertRaisesRegex(ValueError,"indeterminate"):
            submit(4,4_000_000_000-10,jpg.tobytes()+b"changed bytes")
        with self.assertRaisesRegex(ValueError,"Delayed"):
            submit(5,5_000_000_000,jpg.tobytes(),8_000_000_000)
        with self.assertRaises(OSError):
            submit(6,6_000_000_000,b"invalid jpeg")

    def test_evaluation_denominators_and_zero_coverage(self):
        rows = [dict(trial=str(i),condition="fixture",module="pad",truth="attack",result=r,latency_ms="10")
                for i,r in enumerate(["live","suspected_spoof","unavailable","uncertain"])]
        metrics=evaluate(rows)["overall"]
        self.assertEqual(metrics["APCER"]["rate"],.25)
        self.assertEqual(metrics["by_module"]["pad"]["unavailable"]["denominator"],4)
        self.assertIsNone(metrics["BPCER"]["wilson95"])
        with self.assertRaises(ValueError):
            evaluate(rows+rows)

    def test_sqlite_capacity_and_readonly_failures_roll_back(self):
        s = Store(self.root)
        try:
            sid = s.transition("start")["session"]["id"]
            pages = s.db.execute("PRAGMA page_count").fetchone()[0]
            s.db.execute(f"PRAGMA max_page_count={pages}")
            with self.assertRaises(sqlite3.OperationalError) as failure, s.db:
                s.append(sid,"fixture",0,{"text":"x"*200_000})
            self.assertEqual(failure.exception.sqlite_errorcode,sqlite3.SQLITE_FULL)
            self.assertEqual(len(s.rows(sid)),1)
            s.db.execute("PRAGMA query_only=ON")
            with self.assertRaises(sqlite3.OperationalError):
                s.transition("end")
            self.assertEqual(s.current()["status"],"running")
            s.db.execute("PRAGMA query_only=OFF")
            s.transition("end")
            self.assertTrue(s.report(sid)["integrity"]["valid"])
        finally:
            s.db.close()

    def test_invalid_monitoring_region_blocks_assignment(self):
        from backend.driver_zone import DriverFaceTracker
        with patch.dict(os.environ,DRIVE_SENTINEL_DRIVER_ROI="0.8,0,0.8,1"):
            tracker=DriverFaceTracker()
            self.assertEqual(tracker.update([[80,10,15,20]],100,100)["state"],"invalid_driver_zone")

    def test_platform_secret_roundtrip(self):
        record=protect(b"fixture-template")
        self.assertEqual(unprotect(record),b"fixture-template")
        if os.name=="nt":
            self.assertTrue(record.startswith(PREFIX))
            self.assertNotIn(b"fixture-template",record)

    def test_failed_logins_rate_limit_and_password_expiry(self):
        app=create_app(self.root, camera_hub=CameraHub(None,None))
        with TestClient(app,base_url="http://localhost") as c:
            password=(self.root/"examiner-password.txt").read_text()
            for _ in range(12):
                self.assertEqual(c.get("/api/state",auth=("examiner","wrong")).status_code,401)
            self.assertEqual(c.get("/api/state",auth=("examiner",password)).status_code,429)
            access=app.middleware_stack
            while not hasattr(access,"expires"):
                access=access.app
            access.expires=0
            self.assertEqual(c.get("/api/state",auth=("examiner",password)).status_code,401)
            fresh=(self.root/"examiner-password.txt").read_text()
            self.assertNotEqual(password,fresh)
            self.assertEqual(c.get("/api/state",auth=("examiner",fresh)).status_code,200)
