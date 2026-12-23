"""Short cabin-only sequences. Keep the trigger even if recording stops early."""
from hashlib import sha256

SECOND = 1_000_000_000
SPAN = 5 * SECOND
MAX_PENDING = 8


def sample(frames, trigger, after=False):
    # Up to one frame per half second, plus the two closest neighbours.
    # Keep the original JPEGs. Never manufacture a frame to fill a gap.
    selected = {}
    for f in frames:
        delta = f.received_ns - trigger
        if (delta > 0) != after or not 0 < abs(delta) <= SPAN:
            continue
        bucket = (abs(delta) - 1) // (SECOND // 2)
        if bucket not in selected or abs(delta) > abs(selected[bucket].received_ns - trigger):
            selected[bucket] = f
    nearby = [f for f in frames if 0 < abs(f.received_ns-trigger) <= SPAN
              and (f.received_ns > trigger) == after]
    keep = {f.received_ns: f for f in selected.values()}
    for f in sorted(nearby, key=lambda f: abs(f.received_ns-trigger))[:2]:
        keep[f.received_ns] = f
    return [keep[k] for k in sorted(keep)]


def manifest(frames, trigger):
    return [{"frame_seq": f.seq, "receipt_at": f.received_at,
             "offset_ms": (f.received_ns-trigger)/1_000_000,
             "sha256": sha256(f.jpeg).hexdigest()} for f in frames]


def attach(events, session_id):
    by_seq = {}
    for event in events:
        payload = event.get("payload")
        if not isinstance(payload, dict) or not isinstance(payload.get("frames"), list):
            continue
        seq = event.get("seq")
        if type(seq) is not int:
            continue
        if event.get("kind") == "cabin_zone_state_changed":
            by_seq[seq] = event
            target = event
        elif event.get("kind") == "cabin_replay_saved" and type(payload.get("incident_seq")) is int:
            target = by_seq.get(payload["incident_seq"])
            if target is None:
                continue
        else:
            continue
        target.setdefault("replay", []).extend(
            {**item, "url": f"/api/replay/{session_id}/{seq}/{i}"}
            for i, item in enumerate(payload["frames"]) if isinstance(item, dict))


def expected_media(events, expected):
    incidents = set()
    for e in events:
        if e.get("kind") not in ("cabin_zone_state_changed", "cabin_replay_saved"):
            continue
        p, seq = e.get("payload"), e.get("seq")
        if not isinstance(p, dict) or type(seq) is not int:
            return False
        after = e["kind"] == "cabin_replay_saved"
        if after:
            target = p.get("incident_seq")
            if type(target) is not int or target not in incidents:
                return False
            incidents.remove(target)
        elif "frames" not in p:
            continue  # Old sessions and ordinary observations.
        else:
            incidents.add(seq)
        frames = p.get("frames")
        if not isinstance(frames, list) or not 1 <= len(frames) <= 13:
            return False
        last = 0 if after else -5001
        for i, item in enumerate(frames):
            if not isinstance(item, dict) or not isinstance(item.get("sha256"), str):
                return False
            offset = item.get("offset_ms")
            if type(offset) not in (int, float) or not -5000 <= offset <= 5000 or not last < offset:
                return False
            expected[seq, f"replay_{i}"] = item["sha256"]
            last = offset
        if not after and last != 0:
            return False
    return True
