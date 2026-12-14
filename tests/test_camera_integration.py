from datetime import datetime, timezone
from pathlib import Path
import sqlite3
import tempfile
import time
import unittest

from tests.examiner_client import TestClient

from backend.app import create_app
from backend.cameras import Frame
from backend.evidence import Cal, Evidence
from backend.store import Store


def make_frame(camera, seq, ns=None, jpeg=None):
    ns = time.monotonic_ns() if ns is None else ns
    utc = datetime.now(timezone.utc).isoformat(timespec="milliseconds")
    return Frame(camera, seq, jpeg or (b"\xff\xd8"+camera.encode()+b"\xff\xd9"),ns,utc,2,ns-2_000_000,ns+123)


class FixtureHub:
    def __init__(self):
        self.latest = {}
        self.callback = None

    def start(self, callback):
        self.callback = callback

    def stop(self):
        self.latest.clear()

    def get_latest(self, camera):
        return self.latest.get(camera)

    def state(self):
        return {name:{"status":"connected","url":f"/api/cameras/{name}/frame"} if self.get_latest(name)
                else {"status":"reconnecting","url":None} for name in ("driver","cabin")}

    def feed(self, camera, seq):
        import cv2, numpy as np
        image = np.full((48,64,3), 100 if camera == "cabin" else 150, np.uint8)
        ok, encoded = cv2.imencode(".jpg",image)
        assert ok
        frame = make_frame(camera,seq,jpeg=encoded.tobytes())
        self.latest[camera] = frame
        self.callback(frame)
        return frame


class CameraIntegrationTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)

    def test_two_streams_late_evidence_report_refresh_and_tamper(self):
        hub = FixtureHub()
        with TestClient(create_app(self.temp.name,serve_ui=False,camera_hub=hub,calibration={})) as client:
            with client.websocket_connect("/ws") as ws:
                self.assertIsNone(ws.receive_json()["session"])
                sid = client.post("/api/session/start").json()["session"]["id"]
                self.assertEqual(ws.receive_json()["session"]["id"],sid)
                driver = hub.feed("driver",1)
                receipt = client.get("/api/cameras/driver/frame")
                self.assertEqual(receipt.content,driver.jpeg)
                self.assertEqual(receipt.headers["x-frame-seq"],"1")
                self.assertGreater(int(receipt.headers["x-receipt-unix-ms"]),0)
                self.assertEqual(receipt.headers["cache-control"],"no-store")
                self.assertEqual(receipt.headers["cross-origin-resource-policy"],"same-origin")
                self.assertEqual(client.get("/api/cameras/cabin/frame").status_code,503)
                press = client.post("/api/pedal",json={"pedal":"brake","pressed":True}).json()["events"][-1]
                self.assertEqual([x["status"] for x in press["evidence"]],["pending","pending"])
                phone = hub.feed("cabin",1)
                self.assertEqual(client.get("/api/cameras/cabin/frame").content,phone.jpeg)
                deadline = time.monotonic()+3
                found = None
                while time.monotonic() < deadline:
                    s = ws.receive_json()
                    for evt in s["events"]:
                        if evt["seq"]==press["seq"] and evt["evidence"][1]["status"]=="approximate":
                            found = evt["evidence"]
                    if found:
                        break
                self.assertIsNotNone(found)
                self.assertEqual(s["cameras"]["cabin"]["time_basis"],"receipt_only")
                self.assertIsNone(s["cameras"]["cabin"]["capture_at"])
            client.post("/api/session/end")
            report = client.get(f"/api/report/{sid}").json()
            self.assertTrue(report["integrity"]["valid"])
            self.assertTrue(report["integrity"]["evidence_valid"])
            event = next(e for e in report["events"] if e["seq"] == press["seq"])
            self.assertEqual(len([e for e in report["events"] if e["kind"] == "pedal_pressed"]),1)
            self.assertEqual(client.get(event["evidence"][0]["url"]).content,driver.jpeg)
            self.assertEqual(client.get(event["evidence"][1]["url"]).content,phone.jpeg)
            self.assertIsNone(event["evidence"][0]["uncertainty_ms"])
            self.assertGreaterEqual(event["evidence"][1]["receipt_session_ms"],event["elapsed_ms"])
        with TestClient(create_app(self.temp.name,serve_ui=False,calibration={})) as reopened:
            self.assertTrue(reopened.get(f"/api/integrity/{sid}").json()["valid"])
            self.assertEqual(reopened.get(event["evidence"][1]["url"]).content,phone.jpeg)
            db = sqlite3.connect(Path(self.temp.name)/"sessions.sqlite3")
            with db:
                db.execute("UPDATE evidence_jpegs SET jpeg=? WHERE camera='cabin'",(b"altered",))
            db.close()
            result = reopened.get(f"/api/integrity/{sid}").json()
            self.assertFalse(result["valid"])
            self.assertFalse(result["evidence_valid"])
            self.assertTrue(result["signature_valid"])
            self.assertEqual(reopened.get(event["evidence"][1]["url"]).status_code,404)

    def test_pause_and_new_session_never_use_previous_frames(self):
        n = [1_000_000_000]
        store = Store(self.temp.name,clock=lambda:n[0])
        self.addCleanup(store.db.close)
        cal = {"cabin":Cal(delay_ms=120,uncertainty_ms=40)}
        e = Evidence(store,calibration=cal,clock=lambda:n[0])
        one = e.action("start")["session"]["id"]
        n[0] += 310_000_000
        press = e.pedal("clutch",True)["events"][-1]
        n[0] += 100_000_000
        e.record(make_frame("cabin",3,n[0]))
        e.action("pause")
        ev = store.report(one)["events"][press["seq"]-1]["evidence"]
        self.assertEqual(ev[0]["status"],"missing")
        self.assertEqual(ev[1]["status"],"matched")
        self.assertEqual(ev[1]["offset_ms"],-20)
        self.assertEqual(ev[1]["capture_session_ms"],290)
        self.assertEqual(ev[1]["receipt_session_ms"],410)
        self.assertIsNotNone(ev[1]["capture_at"])
        self.assertEqual(ev[1]["uncertainty_ms"],40)
        n[0] += 1_000_000_000
        e.record(make_frame("cabin",4,n[0]))
        e.action("resume")
        n[0] += 30_000_000
        e.record(make_frame("cabin",20,n[0]))   # projected capture before resume, reject
        other = e.pedal("brake",True)["events"][-1]
        n[0] += 1_000_000
        e.action("end")
        r = store.report(one)
        self.assertEqual(r["events"][other["seq"]-1]["evidence"][1]["status"],"missing")
        self.assertTrue(r["integrity"]["valid"])
        n[0] += 1_000_000
        two = e.action("start")["session"]["id"]
        e.record(make_frame("driver",5,n[0]-2_000_000))
        n[0] += 1_000_000
        press2 = e.pedal("brake",True)["events"][-1]
        e.action("end")
        self.assertEqual(store.report(two)["events"][press2["seq"]-1]["evidence"][0]["status"],"missing")


if __name__ == "__main__":
    unittest.main()
