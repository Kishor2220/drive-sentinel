import unittest

from backend.sync import FrameTime, correlate


class ReplayTests(unittest.TestCase):
    def setUp(self):
        self.driver = FrameTime("A","webcam-1","driver",3040,3045)
        self.late = FrameTime("A","phone-1","cabin",2980,3170)

    def test_match_preserves_signed_offsets_and_transport(self):
        result = correlate("A",3000,[self.driver,self.late])
        self.assertEqual(result["driver"]["offset_ms"],40)
        self.assertEqual(result["cabin"]["offset_ms"],-20)
        self.assertEqual(result["cabin"]["transport_ms"],190)

    def test_late_arrival_updates_same_event(self):
        timeline = {"pedal-1":correlate("A",3000,[self.driver])}
        self.assertEqual(timeline["pedal-1"]["cabin"]["status"],"pending")
        timeline["pedal-1"] = correlate("A",3000,[self.driver,self.late])
        self.assertEqual(len(timeline),1)
        self.assertEqual(timeline["pedal-1"]["cabin"]["frame_id"],"phone-1")

    def test_missing_cross_session_and_receipt_only(self):
        foreign = FrameTime("B","foreign","cabin",6040,6040)
        uncertain = FrameTime("A","receipt","cabin",6000,6000,"receipt_only")
        result = correlate("A",6000,[self.driver,self.late,foreign,uncertain],finalized=True)
        self.assertEqual(result,{"driver":{"status":"missing"}, "cabin":{"status":"missing"}})

    def test_replay_deterministic_for_different_arrival_orders(self):
        frames = [self.late,self.driver,FrameTime("A","webcam-0","driver",2960,3050)]
        self.assertEqual(correlate("A",3000,frames),correlate("A",3000,list(reversed(frames))))
