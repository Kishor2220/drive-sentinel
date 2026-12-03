import unittest

from tools.measure_camera_latency import CueDetector, canvas_box_to_roi, displayed_image_box, summarize_ns


class OpticalLatencyMathTests(unittest.TestCase):
    def test_percentiles_and_units(self):
        result = summarize_ns([n * 1_000_000 for n in range(20, 0, -1)])
        self.assertEqual(result, {"samples": 20, "min_ms": 1, "median_ms": 10.5, "p95_ms": 19, "max_ms": 20})

    def test_letterboxed_preview_drag_maps_to_source_coordinates(self):
        box = displayed_image_box((1600, 900), (400, 400))
        self.assertEqual(box, (0, 87, 400, 225))
        self.assertEqual(canvas_box_to_roi((40, 110), (360, 290), box), (.1, .10222222222222223, .9, .9022222222222223))
        self.assertIsNone(canvas_box_to_roi((1, 1), (5, 5), box))

    def test_rejects_unsound_delays(self):
        for invalid in ([], [-1], [1.3]):
            with self.subTest(invalid=invalid), self.assertRaises(ValueError):
                summarize_ns(invalid)

    def test_confirmed_transition_uses_first_receipt(self):
        detector = CueDetector()
        detector.arm("green", 200)
        self.assertIsNone(detector.consume("green", 199))
        self.assertIsNone(detector.consume("green", 220))
        self.assertIsNone(detector.consume(None, 230))
        self.assertIsNone(detector.consume("green", 240))
        self.assertIsNone(detector.consume("green", 240))
        self.assertEqual(detector.consume("green", 260), 40)
        detector.arm("magenta", 300)
        self.assertIsNone(detector.consume("green", 350))
        self.assertIsNone(detector.consume("magenta", 380))
        self.assertEqual(detector.consume("magenta", 420), 80)
