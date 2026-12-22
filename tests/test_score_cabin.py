"""Synthetic sessions exercise the actual signed event store and offline scoring."""
import contextlib
import csv
import io
import json
from pathlib import Path
import tempfile
import unittest

from backend.store import Store
from tools.score_cabin import FIELDS, main, score


class CabinScoreTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.ms = 0
        self.store = Store(self.root, clock=lambda: self.ms*1_000_000)
        self.addCleanup(self.store.db.close)
        self.sid = self.store.transition("start")["session"]["id"]

    def event(self, ms, zones=(), state="clear"):
        self.ms = ms
        self.store.record_intervention(dict(state="suspected_intrusion" if zones else state,
                                            instructor_zones=list(zones)))

    def finish(self):
        self.ms = 1000
        self.store.transition("end")
        return self.store.report(self.sid)

    def label(self, start, end, zone="", condition="day"):
        return dict(session_id=self.sid, trial=str(start), condition=condition,
                    start_ms=str(start), end_ms=str(end), truth="reach" if zone else "normal", zone=zone)

    def test_multi_zone_delays_and_normal_false_alert(self):
        self.event(50, ["wheel"])
        self.event(101, ["wheel"])
        self.event(175, ["wheel","gear"])
        self.event(230, ["gear"])
        self.event(350)
        self.event(400, ["gear"])
        result = score(self.finish(), [self.label(400,600), self.label(100,400,"gear")])
        overall = result["overall"]
        self.assertEqual(result["zone_onsets_outside_windows"], 1)
        self.assertEqual(overall["correct_zone_recall"]["rate"], 1)
        self.assertEqual(overall["median_matched_delay_ms"], 75)
        self.assertEqual(overall["normal_windows_with_new_alert"]["rate"], 1)
        self.assertEqual(result["trials"][0]["alerts"], ["gear"])

    def test_wrong_zone_unknown_outage_and_silence_do_not_improve_recall(self):
        self.event(50,["gear"])
        self.event(150,state="review_required")
        self.event(250,state="image_quality_unavailable")
        self.event(350,["wheel"])
        summary = score(self.finish(), [self.label(i,i+100,"wheel","dim" if i<300 else "day")
                                       for i in range(0,500,100)])
        r = summary["overall"]
        self.assertEqual(r["missed_reaches"],4)
        self.assertEqual(r["correct_zone_recall"]["rate"],.2)
        self.assertEqual(r["reach_windows_with_wrong_zone"],1)
        self.assertEqual(r["windows_with_review"],1)
        self.assertEqual(r["windows_with_uncertainty_or_outage"],1)
        self.assertEqual(r["windows_without_cabin_transition"],1)
        self.assertIsNone(r["normal_windows_with_new_alert"]["rate"])
        self.assertEqual(summary["conditions"]["dim"]["correct_zone_recall"]["rate"],0)

    def test_held_alert_is_not_reused(self):
        self.event(150,["wheel"])
        self.event(200,["wheel"])
        r = score(self.finish(), [self.label(100,200,"wheel"), self.label(200,300,"wheel")])
        self.assertEqual([t["delay_ms"] for t in r["trials"]], [50,None])

    def test_pause_breaks_continuity_and_no_data_is_counted(self):
        self.event(150,["wheel"])
        self.ms = 170
        self.store.transition("pause")
        self.ms = 200
        self.store.transition("resume")
        self.event(250,["wheel"])
        r = score(self.finish(), [self.label(0,100), self.label(100,200,"wheel"),
                                  self.label(200,300,"wheel")])
        self.assertEqual(r["overall"]["normal_windows_without_cabin_transition"],1)
        self.assertEqual(r["trials"][2]["delay_ms"],20)

    def test_outage_spans_silent_window_and_partial_recovery(self):
        self.event(50, state="image_quality_unavailable")
        self.event(300)
        self.event(400, state="uncertain")
        self.event(500)
        result = score(self.finish(), [self.label(100,200,"wheel"), self.label(200,350),
                                       self.label(350,400), self.label(500,600)])
        self.assertEqual([r["uncertain"] for r in result["trials"]], [True, True, False, False])
        self.assertEqual(result["overall"]["windows_overlapping_uncertainty_or_outage"], 2)
        self.assertEqual(result["overall"]["windows_with_uncertainty_or_outage"], 0)
        self.assertEqual(result["overall"]["missed_reaches"], 1)
        self.assertEqual(result["trials"][0]["transitions"], 0)

    def test_review_carries_into_window_but_stops_at_pause(self):
        self.event(20, state="review_required")
        self.ms = 180
        self.store.transition("pause")
        self.ms = 240
        self.store.transition("resume")
        result = score(self.finish(), [self.label(100,180), self.label(180,300)])
        self.assertEqual([r["review"] for r in result["trials"]], [True, False])
        self.assertEqual(result["overall"]["windows_overlapping_review"], 1)
        self.assertEqual(result["overall"]["windows_with_review"], 0)
        self.assertEqual(result["overall"]["windows_without_cabin_transition"], 2)
        self.assertEqual(result["overall"]["normal_windows_with_new_alert"]["count"], 0)

    def test_bad_labels_and_invalid_report_rejected(self):
        report = self.finish()
        first = self.label(0,100,"gear")
        for rows in ([],[first,self.label(80,200)],[first,first],[self.label(0,0)],
                     [self.label(0,1001)],[dict(first,session_id="elsewhere")],
                     [dict(first,zone="")],[dict(first,truth="normal")]):
            with self.assertRaises(ValueError):
                score(report, rows)
        report["integrity"]["valid"] = False
        with self.assertRaises(ValueError):
            score(report, [first])

    def test_cli_does_not_copy_participant_fields(self):
        self.event(5)
        report = self.finish()
        report["identity_observations"] = ["private-example"]
        path = self.root/"report.json"
        path.write_text(json.dumps(report), encoding="utf-8")
        labels = self.root/"labels.csv"
        with labels.open("w", newline="", encoding="utf-8") as f:
            writer = csv.DictWriter(f, fieldnames=FIELDS)
            writer.writeheader()
            writer.writerow(self.label(0,100))
        with contextlib.redirect_stdout(io.StringIO()) as out:
            main([str(path),str(labels)])
        self.assertNotIn("private-example", out.getvalue())
        self.assertEqual(json.loads(out.getvalue())["overall"]["windows"],1)
