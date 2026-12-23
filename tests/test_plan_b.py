"""Plan B regression matrix. Synthetic landmarks, never physical evidence."""
from itertools import combinations, permutations
from types import SimpleNamespace
import unittest

from backend.intervention import ZoneMonitor


def hand(x, y=.5):
    return [SimpleNamespace(x=x, y=y) for _ in range(21)]


def repeat(monitor, observations, frames=3, start=100):
    for n in range(frames):
        result = monitor.observe([hand(x) for x, _ in observations], start + 50*n,
                                 [role for _, role in observations])
    return result


class PlanBTests(unittest.TestCase):
    def test_both_seatings_all_visible_subsets_orders_and_zone_combinations(self):
        # Physically separated synthetic wrists. Each bit enables one control zone.
        xs = [.11, .37, .63, .89]
        for roles in (["driver"]*2 + ["instructor"]*2, ["instructor"]*2 + ["driver"]*2):
            for n in range(1, 5):
                for subset in combinations(range(4), n):
                    for order in permutations(subset):
                        for mask in range(16):
                            zones = {str(i): (x-.04,.4,x+.04,.6) for i,x in enumerate(xs)
                                     if mask & (1 << i)}
                            monitor = ZoneMonitor(zones or {"empty":(.01,.01,.05,.05)})
                            for step, indices in enumerate((subset, order, subset[::-1])):
                                result = monitor.observe([hand(xs[i]) for i in indices],
                                                         step*70, [roles[i] for i in indices])
                                if step < 2:
                                    self.assertFalse(result["instructor_zone"])
                            expected = {str(i) for i in subset
                                        if roles[i] == "instructor" and str(i) in zones}
                            with self.subTest(seat=roles[0], order=order, mask=mask):
                                self.assertEqual(result["state"], "suspected_intrusion" if expected else "clear")
                                self.assertEqual(set(result["instructor_zones"]), expected)
                                if expected:
                                    self.assertIn(result["zone"], expected)
                                self.assertTrue(result["advisory"])
                                self.assertEqual(result["ownership"], "uncertain")

    def test_wheel_and_gear_select_the_actual_reach(self):
        for zones in ({"steering":(.2,.2,.4,.8), "gear":(.6,.2,.8,.8)},
                      {"gear":(.6,.2,.8,.8), "steering":(.2,.2,.4,.8)}):
            m = ZoneMonitor(zones)
            repeat(m, [(.3,"driver")], 5, 0)
            r = repeat(m, [(.3,"driver"),(.7,"instructor")], 3, 300)
            self.assertEqual((r["zone"], r["consecutive"]), ("gear", 3))
            self.assertEqual(r["instructor_zones"], ["gear"])
            self.assertEqual(r["review_zones"], [])

    def test_unknown_hand_review_never_inherits_driver_or_instructor_label(self):
        m = ZoneMonitor()
        r = repeat(m, [(.4,"driver"),(.6,"uncertain")])
        self.assertEqual(r["state"], "review_required")
        self.assertEqual(r["review_zones"], ["steering"])
        self.assertFalse(r["instructor_zone"])
        for stamp in (250,300):
            self.assertFalse(m.observe([hand(.6)], stamp, ["instructor"])["instructor_zone"])
        self.assertTrue(m.observe([hand(.6)], 350, ["instructor"])["instructor_zone"])
        lost = m.observe([hand(.6)], 400)
        self.assertEqual(lost["state"], "review_required")
        self.assertFalse(lost["instructor_zone"])

    def test_zero_is_no_observation_and_not_a_clearance(self):
        m = ZoneMonitor()
        repeat(m, [(.5,"instructor")])
        r = m.observe([], 250)
        self.assertEqual((r["state"],r["detected_hands"]), ("uncertain",0))
        self.assertFalse(r["instructor_zone"])
        self.assertEqual(m.observe([hand(.5)], 300, ["instructor"])["consecutive"], 1)

    def test_brief_or_interrupted_reach_does_not_accumulate(self):
        for interruption in ([], [hand(.34)], [hand(.4)[:20]], [hand(float("nan"))],
                             [hand(.1)]*5, [hand(.39), hand(.41)]):
            m = ZoneMonitor()
            repeat(m, [(.4,"instructor")], 2)
            m.observe(interruption, 200)
            self.assertFalse(m.observe([hand(.4)],250,["instructor"])["instructor_zone"])

    def test_independent_reach_survives_distant_crossing(self):
        m = ZoneMonitor()
        repeat(m, [(.10,"driver"),(.24,"driver"),(.6,"instructor")], 2)
        r = m.observe([hand(.16),hand(.18),hand(.6)], 200, ["driver","driver","instructor"])
        self.assertTrue(r["tracking_ambiguous"])
        self.assertEqual(r["state"], "suspected_intrusion")
        self.assertTrue(r["instructor_zone"])
        self.assertTrue(all(t["seat_association"] == "uncertain" for t in r["tracks"][:2]))

    def test_repeat_reverse_and_late_receipts_reset(self):
        for stamp in (150, 100, 651):
            m = ZoneMonitor()
            repeat(m, [(.5,"instructor")], 2)
            self.assertFalse(m.observe([hand(.5)],stamp,["instructor"])["instructor_zone"])

    def test_zone_edge_fingertip_and_exit(self):
        m = ZoneMonitor()
        points = hand(.3)
        points[-1].x = .35
        for stamp in (1, 2, 3):
            r = m.observe([points], stamp, ["instructor"])
        self.assertTrue(r["instructor_zone"])
        self.assertEqual(m.observe([hand(.3)],4,["instructor"])["state"], "clear")
