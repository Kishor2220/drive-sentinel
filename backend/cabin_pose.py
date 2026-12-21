"""Conservative seat/arm association in a calibrated cabin camera image.

This is a geometric hypothesis, not biometric identity or proof of contact.
"""
from math import hypot


def _xy(point):
    return point.x, point.y


def _distance(a, b):
    return hypot(a[0]-b[0], a[1]-b[1])


def _visible(point):
    return (0 <= point.x <= 1 and 0 <= point.y <= 1 and
            getattr(point, "visibility", 0) >= .65 and
            getattr(point, "presence", 0) >= .65)


def associate(hands, poses, driver_side, radius=.07, margin=.035):
    """Return one role per detected hand, or uncertain; never reuse an arm."""
    unknown = ["uncertain"] * len(hands)
    if driver_side not in {"left", "right"} or len(poses) != 2:
        return unknown
    if any(len(pose) != 33 for pose in poses):
        return unknown
    # Require both visible upper bodies and four visible shoulder/elbow/wrist
    # chains. An unobserved competing arm cannot be ruled out.
    indices = (11, 12, 13, 14, 15, 16)
    if any(not _visible(pose[i]) for pose in poses for i in indices):
        return unknown
    centers = [(pose[11].x + pose[12].x)/2 for pose in poses]
    if not ((centers[0] < .45 and centers[1] > .55) or
            (centers[1] < .45 and centers[0] > .55)):
        return unknown
    arms = []
    for pose, center in zip(poses, centers):
        side = "left" if center < .5 else "right"
        role = "driver" if side == driver_side else "instructor"
        for shoulder, elbow, wrist in ((11, 13, 15), (12, 14, 16)):
            a, b, c = (_xy(pose[i]) for i in (shoulder, elbow, wrist))
            if not (.015 <= _distance(a, b) <= .60 and
                    .015 <= _distance(b, c) <= .60):
                return unknown
            arms.append((role, c))
    if any(len(hand) != 21 or not all(0 <= v <= 1 for v in _xy(hand[0])) for hand in hands):
        return unknown
    candidates = []
    for hand in hands:
        distances = sorted((_distance(_xy(hand[0]), wrist), i)
                           for i, (_, wrist) in enumerate(arms))
        best, arm = distances[0]
        candidates.append(arm if best <= radius and distances[1][0]-best >= margin else None)
    return [arms[arm][0] if arm is not None and candidates.count(arm) == 1 else "uncertain"
            for arm in candidates]
