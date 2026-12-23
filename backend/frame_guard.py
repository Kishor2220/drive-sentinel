"""Receipt continuity and conservative stationary-image detection."""
from hashlib import sha256
from io import BytesIO

import numpy as np
from PIL import Image

from .lighting import thumbnail


class FrameGuard:
    def __init__(self):
        self.last = {}

    def accept(self, frame, now):
        stamp = frame.received_ns
        if not 0 <= now-stamp <= 2_000_000_000:
            raise ValueError("Delayed camera observation")
        old = self.last.get(frame.camera)
        fingerprint = sha256(frame.jpeg).digest()
        if old and (stamp <= old[0] or frame.seq <= old[1] or fingerprint == old[2]):
            raise ValueError("Duplicate or out-of-order camera observation")
        with Image.open(BytesIO(frame.jpeg),formats=("JPEG",)) as image:
            if image.width * image.height > 12_000_000:
                raise ValueError("Invalid camera dimensions")
            # Decode before retaining evidence. A header alone cannot prove completeness.
            image.load()
            thumb = np.asarray(image.convert("L").resize((32,24)), dtype=np.int16)
            exposure = thumbnail(image)
        anchor, since = thumb, stamp
        if old and stamp-old[0] <= 2_000_000_000 and np.abs(thumb-old[3]).mean() < .12:
            anchor, since = old[3], old[4]
        self.last[frame.camera] = (stamp, frame.seq, fingerprint, anchor, since)
        if stamp-since >= 3_000_000_000:
            raise ValueError("Scene motion is indeterminate")
        return exposure
