"""Synthetic geometry tests for provisional seat association."""
from types import SimpleNamespace
import unittest

from backend.cabin_pose import associate
from backend.intervention import ZoneMonitor


def point(x, y, visibility=1.):
    return SimpleNamespace(x=x, y=y, visibility=visibility, presence=visibility)


def pose(center, wrists):
    p = [point(center, .3) for _ in range(33)]
    for a, b, c, offset, wrist in ((11,13,15,-.04,wrists[0]), (12,14,16,.04,wrists[1])):
        p[a] = point(center+offset,.25)
        p[b] = point((center+offset+wrist[0])/2,.4)
        p[c] = point(*wrist)
    return p


def hand(x, y=.55):
    return [point(x,y) for _ in range(21)]


class CabinPoseTests(unittest.TestCase):
    def setUp(self):
        self.poses = [pose(.22,[(.13,.55),(.35,.55)]),
                      pose(.78,[(.61,.55),(.9,.55)])]
        self.hands = [hand(.13),hand(.35),hand(.61),hand(.9)]

    def test_unique_arm_association_and_side_calibration(self):
        self.assertEqual(associate(self.hands,self.poses,"left"),
                         ["driver","driver","instructor","instructor"])
        self.assertEqual(associate(self.hands,self.poses[::-1],"right"),
                         ["instructor","instructor","driver","driver"])

    def test_missing_or_low_confidence_pose_is_uncertain(self):
        self.assertEqual(associate(self.hands,self.poses[:1],"left"), ["uncertain"]*4)
        self.poses[1][15].visibility=.2
        self.assertEqual(associate(self.hands,self.poses,"left"), ["uncertain"]*4)

    def test_ambiguous_wrist_and_duplicate_arm_are_uncertain(self):
        self.assertEqual(associate([hand(.13),hand(.14)],self.poses,"left"),
                         ["uncertain","uncertain"])
        self.poses[1][15]=point(.36,.55)
        self.assertEqual(associate([hand(.355)],self.poses,"left"), ["uncertain"])

    def test_instructor_zone_requires_consecutive_same_role(self):
        monitor = ZoneMonitor(confirmations=2)
        monitor.observe([hand(.61)],100,["instructor"])
        result=monitor.observe([hand(.61)],130,["instructor"])
        self.assertTrue(result["instructor_zone"])
        self.assertEqual(result["tracks"][0]["ownership"],"uncertain")
        lost=monitor.observe([hand(.61)],160)
        self.assertFalse(lost["instructor_zone"])
        self.assertEqual(lost["tracks"][0]["seat_association"],"uncertain")

    def test_conflicting_roles_preserve_review_without_seat_claim(self):
        monitor=ZoneMonitor(confirmations=2)
        monitor.observe([hand(.5)],100,["driver"])
        result=monitor.observe([hand(.5)],130,["driver"])
        self.assertEqual(result["state"],"clear")
        extra=monitor.observe([hand(.5),hand(.15),hand(.9)],160,["driver"]*3)
        self.assertTrue(extra["extra_hands"])
        self.assertEqual(extra["state"],"review_required")
        self.assertEqual(extra["seat_counts"]["uncertain"], 3)
        self.assertFalse(extra["instructor_zone"])


if __name__ == "__main__":
    unittest.main()
