"""Synthetic geometry tests; not a measurement of MediaPipe detection accuracy."""
import unittest
from types import SimpleNamespace

from backend.intervention import ZoneMonitor


def hand(x, y=.5):
    return [SimpleNamespace(x=x, y=y) for _ in range(21)]


class CabinTrackingTests(unittest.TestCase):
    def test_four_visible_hands_without_zone_entry_are_ordinary(self):
        monitor = ZoneMonitor()
        result = monitor.observe([hand(.1), hand(.3), hand(.7), hand(.9)], 100)
        self.assertEqual(result["detected_hands"], 4)
        self.assertEqual(len({t["id"] for t in result["tracks"]}), 4)
        self.assertTrue(result["extra_hands"])
        self.assertEqual(result["state"], "clear")
        self.assertEqual(result["ownership"], "uncertain")

    def test_reordered_detections_preserve_distinct_tracklets(self):
        monitor = ZoneMonitor()
        first = monitor.observe([hand(.2), hand(.8)], 100)["tracks"]
        second = monitor.observe([hand(.81), hand(.21)], 130)["tracks"]
        self.assertEqual([t["id"] for t in second], [first[1]["id"], first[0]["id"]])

    def test_different_hand_cannot_inherit_zone_confirmation(self):
        monitor = ZoneMonitor(confirmations=2)
        first = monitor.observe([hand(.36)], 100)
        second = monitor.observe([hand(.64)], 130)
        self.assertNotEqual(first["tracks"][0]["id"], second["tracks"][0]["id"])
        self.assertEqual(second["consecutive"], 1)
        self.assertEqual(second["state"], "observing")

    def test_crossing_is_uncertain(self):
        monitor = ZoneMonitor(confirmations=2)
        monitor.observe([hand(.44), hand(.56)], 100)
        result = monitor.observe([hand(.49), hand(.51)], 130)
        self.assertEqual(result["state"], "uncertain")
        self.assertTrue(result["tracking_ambiguous"])
        self.assertEqual(result["consecutive"], 0)
        self.assertEqual(monitor.observe([hand(.49)], 160)["consecutive"], 1)

    def test_missing_gap_and_reset_clear_confirmation(self):
        monitor = ZoneMonitor(confirmations=2)
        first = monitor.observe([hand(.5)], 100)
        monitor.observe([], 130)
        second = monitor.observe([hand(.5)], 160)
        self.assertNotEqual(first["tracks"][0]["id"], second["tracks"][0]["id"])
        self.assertEqual(second["consecutive"], 1)
        self.assertEqual(monitor.observe([hand(.5)], 1000)["consecutive"], 1)
        monitor.reset()
        self.assertEqual(monitor.observe([hand(.5)], 1030)["consecutive"], 1)

    def test_invalid_landmarks_do_not_assert_count(self):
        monitor = ZoneMonitor()
        result = monitor.observe([hand(.5)[:20]], 100)
        self.assertEqual(result["state"], "uncertain")
        self.assertIsNone(result["detected_hands"])
        self.assertEqual(result["tracks"], [])


if __name__ == "__main__":
    unittest.main()
