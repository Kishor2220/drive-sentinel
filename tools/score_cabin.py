"""Score new instructor-zone alerts against independently timed stationary trials."""
import argparse
import csv
import json
from pathlib import Path
from statistics import median

from tools.evaluate import rate

FIELDS = ("session_id", "trial", "condition", "start_ms", "end_ms", "truth", "zone")


def observations(report):
    """Extract only new zone onsets. Repeated telemetry is not another alert."""
    session = report["session"]
    integrity = report["integrity"]
    events = report["events"]
    if (session["status"] != "ended" or integrity["valid"] is not True
            or type(session["elapsed_ms"]) is not int
            or integrity["signature_valid"] is not True or not events
            or integrity["events_checked"] != len(events)
            or events[0]["kind"] != "session_started" or events[-1]["kind"] != "session_ended"
            or events[-1]["elapsed_ms"] != session["elapsed_ms"]):
        raise ValueError("Use a completed, integrity-valid report with all events.")
    active = set()
    last = 0
    for seq, event in enumerate(events, 1):
        stamp = event["elapsed_ms"]
        if (event["seq"] != seq or event["session_id"] != session["id"]
                or type(stamp) is not int or stamp < last):
            raise ValueError("Inconsistent session timeline.")
        last = stamp
        if event["kind"] in {"session_paused", "session_running"}:
            active.clear()
            # A session boundary ends any prior review/outage without
            # fabricating a cabin transition or another alert.
            yield stamp, set(), None, False
        if event["kind"] != "cabin_zone_state_changed":
            continue
        p = event["payload"]
        state = p["state"]
        zones = p["instructor_zones"]
        if (not isinstance(zones, list) or any(not isinstance(z, str) or not z.strip() for z in zones)
                or len(zones) != len(set(zones)) or bool(zones) != (state == "suspected_intrusion")):
            raise ValueError("Expected Plan B instructor-zone observations.")
        current = set(zones)
        yield stamp, current - active, state, bool(p.get("review_zones"))
        # A retrospective two-frame review supplements the live observation.
        # It cannot end a simultaneous sustained reach on the same or another control.
        if state != "review_required" or p.get("reason") != "brief_reach":
            active = current


def trials(rows, session):
    result = []
    seen = set()
    for row in rows:
        if (set(row) != set(FIELDS) or any(not isinstance(v, str) or v != v.strip()
                                           for v in row.values())):
            raise ValueError("Malformed trial row.")
        trial, truth, zone = row["trial"], row["truth"], row["zone"]
        start, end = int(row["start_ms"]), int(row["end_ms"])
        if (row["session_id"] != session["id"] or not trial or trial in seen
                or not row["condition"] or truth not in {"reach", "normal"}
                or bool(zone) != (truth == "reach")
                or not 0 <= start < end <= session["elapsed_ms"]):
            raise ValueError("Invalid trial, session, label or window.")
        seen.add(trial)
        result.append((start, end, trial, row["condition"], zone))
    if not result:
        raise ValueError("Provide at least one labelled window.")
    result.sort()
    if any(a[1] > b[0] for a, b in zip(result, result[1:])):
        raise ValueError("Overlapping windows would reuse observations.")
    return result


def summarize(items):
    reaches = [r for r in items if r["truth"] == "reach"]
    normal = [r for r in items if r["truth"] == "normal"]
    delays = [r["delay_ms"] for r in reaches if r["delay_ms"] is not None]
    return {
        "windows": len(items),
        "normal_windows_without_cabin_transition": sum(not r["transitions"] for r in normal),
        "correct_zone_recall": rate(len(delays), len(reaches)),
        "missed_reaches": len(reaches) - len(delays),
        "normal_windows_with_new_alert": rate(sum(bool(r["alerts"]) for r in normal), len(normal)),
        "reach_windows_with_wrong_zone": sum(bool(r["other_zones"]) for r in reaches),
        "median_matched_delay_ms": median(delays) if delays else None,
        # Preserve the original transition-only metrics for older reports.
        "windows_with_review": sum(r["review_event"] for r in items),
        "windows_with_uncertainty_or_outage": sum(r["uncertain_event"] for r in items),
        "windows_overlapping_review": sum(r["review"] for r in items),
        "windows_overlapping_uncertainty_or_outage": sum(r["uncertain"] for r in items),
        "windows_without_cabin_transition": sum(not r["transitions"] for r in items),
    }


def flags(observation):
    _, _, state, unassigned = observation
    return (unassigned or state == "review_required",
            state in {"uncertain", "unavailable", "image_quality_unavailable"})


def score(report, rows):
    timeline = list(observations(report))
    windows = trials(rows, report["session"])
    i = outside = 0
    results = []
    for start, end, trial, condition, zone in windows:
        while i < len(timeline) and timeline[i][0] < start:
            outside += len(timeline[i][1])
            i += 1
        alerts = set()
        prior_review = prior_uncertain = False
        review_event = uncertain_event = False
        # An existing review/outage overlaps the window until superseded.
        # Never carry forward alert onsets or count an old event twice.
        if i and (i == len(timeline) or timeline[i][0] > start):
            prior_review, prior_uncertain = flags(timeline[i-1])
        delay = None
        transitions = 0
        while i < len(timeline) and timeline[i][0] < end:
            stamp, new, state, _ = timeline[i]
            if state is not None:
                transitions += 1
            alerts.update(new)
            if zone in new and delay is None:
                delay = stamp - start
            needs_review, obscured = flags(timeline[i])
            review_event |= needs_review
            uncertain_event |= obscured
            i += 1
        results.append(dict(trial=trial, condition=condition, truth="reach" if zone else "normal",
                            expected_zone=zone, alerts=sorted(alerts), delay_ms=delay,
                            other_zones=sorted(alerts - {zone}), transitions=transitions,
                            review_event=review_event, uncertain_event=uncertain_event,
                            review=prior_review or review_event,
                            uncertain=prior_uncertain or uncertain_event))
    outside += sum(len(t[1]) for t in timeline[i:])
    conditions = sorted({r["condition"] for r in results})
    return {
        "overall": summarize(results),
        "conditions": {c: summarize([r for r in results if r["condition"] == c]) for c in conditions},
        "zone_onsets_outside_windows": outside,
        "trials": results,
        "scope": "Logged alert onsets only. Silence does not establish visibility or clearance.",
    }


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("report", type=Path)
    parser.add_argument("labels", type=Path)
    args = parser.parse_args(argv)
    try:
        report = json.loads(args.report.read_text(encoding="utf-8-sig"))
        with args.labels.open(encoding="utf-8-sig", newline="") as f:
            reader = csv.DictReader(f, strict=True)
            if tuple(reader.fieldnames or ()) != FIELDS:
                raise ValueError("Unexpected label header.")
            result = score(report, reader)
        print(json.dumps(result, indent=2, allow_nan=False))
    except (ValueError, KeyError, IndexError, OSError, csv.Error, TypeError, AttributeError) as exc:
        parser.exit(2, f"Check the Plan B report and independent labels. {exc}\n")


if __name__ == "__main__":
    main()
