"""Synthetic evidence and bench fixtures only."""
import io
import tempfile
import unittest

from backend.evidence import Evidence
from backend.reports import pdf_report
from backend.store import Store
from tests.test_camera_integration import make_frame
from tests.test_lighting import solid
from tools.hall_check import check


class DemoTests(unittest.TestCase):
    def test_replay_window_and_no_cross_session_media(self):
        with tempfile.TemporaryDirectory() as folder:
            now = 1_000_000_000
            store = Store(folder, clock=lambda: now)
            try:
                evidence = Evidence(store, clock=lambda: now)
                sid = evidence.action("start")["session"]["id"]
                jpeg = solid(120)
                for i in range(121):
                    now += 100_000_000
                    frame = make_frame("cabin", i, now, jpeg)
                    evidence.record(frame)
                    if i == 60:
                        evidence.cabin({"state":"review_required", "review_zones":["gear"]}, frame)
                    evidence.flush()
                evidence.action("end")
                report = store.report(sid)
                self.assertTrue(report["integrity"]["valid"])
                incident, = [e for e in report["events"] if e.get("replay")]
                offsets = [f["offset_ms"] for f in incident["replay"]]
                self.assertLessEqual(len(offsets), 25)
                self.assertEqual(offsets, sorted(set(offsets)))
                self.assertEqual((offsets[0], offsets[-1]), (-5000, 5000))
                self.assertTrue({-100, 0, 100}.issubset(offsets))
                other = evidence.action("start")["session"]["id"]
                self.assertIsNone(store.replay_image(other, incident["seq"], 0))
                evidence.action("end")
                with store.db:
                    store.db.execute("DELETE FROM evidence_jpegs WHERE session_id=?", (sid,))
                self.assertFalse(store.report(sid)["integrity"]["evidence_valid"])
            finally:
                store.db.close()

    def test_pdf_has_all_pages_and_valid_object_offsets(self):
        events = [dict(seq=i, kind="cabin_zone_state_changed",
                       payload={"state":"review_required", "zone":"gear (L)"})
                  for i in range(1, 103)]
        data = pdf_report(dict(session=dict(id="fixture", started_at="test", elapsed_ms=10),
                               events=events, integrity=dict(valid=False), simulated_pedal_presses=0))
        self.assertEqual(data.count(b"cabin_zone_state_changed"), 102)
        self.assertIn(b"#102 ", data)
        self.assertIn(b"gear \\(L\\)", data)
        self.assertIn(b"Page 5 / 5", data)
        self.assertEqual(data.count(b"CHECK FAILED"), 5)
        start = int(data.split(b"startxref\n")[-1].splitlines()[0])
        lines = data[start:].splitlines()
        self.assertEqual(lines[0], b"xref")
        for i in range(1, int(lines[1].split()[1])):
            offset = int(lines[i+2].split()[0])
            self.assertTrue(data[offset:].startswith(f"{i} 0 obj".encode()))

    def test_digital_trace_polarity_bounce_stuck_and_missing_samples(self):
        for level in (0, 1):
            rows = ["ms,brake,clutch"]
            for ms in range(0, 801, 20):
                brake = ms == 40 or 160 <= ms < 320
                clutch = 480 <= ms < 640
                rows.append(f"{ms},{level if brake else 1-level},{level if clutch else 1-level}")
            data = "\n".join(rows)
            self.assertEqual(len(check(io.StringIO(data), level)), 4)
            for invalid in (data + f"\n820,{level},{level}", data.replace("400,", "380,"),
                            "\n".join(rows[:5] + rows[8:]), "\n".join(rows[:23])):
                with self.assertRaises(ValueError):
                    check(io.StringIO(invalid), level)

    def overlapping_reach(self, other_zone):
        from backend.intervention import ZoneMonitor
        from tests.test_plan_b import hand

        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        now = 1_000_000_000
        store = Store(tmp.name, clock=lambda: now)
        self.addCleanup(store.db.close)
        evidence = Evidence(store, clock=lambda: now)
        sid = evidence.action("start")["session"]["id"]
        zones = {"steering": (.2, .2, .4 if other_zone else .8, .8)}
        if other_zone:
            zones["gear"] = (.6, .2, .8, .8)
        monitor = ZoneMonitor(zones)
        for i in range(1, 8):
            now += 100_000_000
            hands = [hand(.3)] + ([hand(.7)] if i in (5, 6) else [])
            status = monitor.observe(hands, i*100, ["instructor"] * len(hands))
            frame = make_frame("cabin", i, now, solid(100 + i))
            evidence.record(frame)
            evidence.cabin(status, frame)
        evidence.action("end")
        report = store.report(sid)
        self.assertTrue(report["integrity"]["valid"])
        return report

    def test_brief_second_hand_on_same_wheel_keeps_its_trigger(self):
        report = self.overlapping_reach(False)
        triggers = [f["frame_seq"] for e in report["events"]
                    for f in e.get("replay", []) if f["offset_ms"] == 0]
        self.assertEqual(triggers, [3, 6])

    def test_brief_gear_review_does_not_restart_ongoing_wheel_alert(self):
        from tools.score_cabin import observations
        report = self.overlapping_reach(True)
        alerts = [zones for _, zones, _, _ in observations(report) if zones]
        self.assertEqual(alerts, [{"steering"}])
