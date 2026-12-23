"""Track examiner-recorded stationary physical acceptance; never certify accuracy."""
import argparse
import csv
import json
import re

CHECKS = (
    "genuine_candidate", "different_candidate", "printed_photo",
    "screen_photo", "prerecorded_video", "random_order", "substitution",
    "multiple_faces", "lighting", "reconnect", "cabin_zones",
    "benign_movement", "simulated_pedals", "optical_calibration",
    "integrity", "report_downloads",
)
FIELDS = ("release", "condition", "check", "status", "observation")
STATUSES = {"pending", "pass", "fail"}


def expected_keys(release, conditions):
    if not re.fullmatch(r"[0-9a-f]{40}", release):
        raise ValueError("Use the full lowercase Git commit SHA")
    if not conditions or any(not c or c != c.strip() for c in conditions):
        raise ValueError("Provide nonempty, trimmed condition labels")
    if len(set(conditions)) != len(conditions):
        raise ValueError("Duplicate condition label")
    return [(condition, check) for condition in conditions for check in CHECKS]


def template(release, conditions):
    return [
        dict(release=release, condition=condition, check=check,
             status="pending", observation="")
        for condition, check in expected_keys(release, conditions)
    ]


def summarize(rows, release, conditions):
    expected = expected_keys(release, conditions)
    allowed = set(expected)
    found = {}
    for row in rows:
        if set(row) != set(FIELDS) or any(not isinstance(v, str) for v in row.values()):
            raise ValueError("Invalid worksheet row")
        key = (row["condition"], row["check"])
        if row["release"] != release or key not in allowed or key in found:
            raise ValueError("Unexpected release, condition, check, or duplicate row")
        status = row["status"]
        if status not in STATUSES:
            raise ValueError("Status must be pending, pass, or fail")
        if status != "pending" and not row["observation"].strip():
            raise ValueError("Pass/fail requires an examiner observation")
        found[key] = status
    groups = {s: [] for s in ("pass", "fail", "pending", "missing")}
    for condition, check in expected:
        status = found.get((condition, check), "missing")
        groups[status].append({"condition": condition, "check": check})
    return {
        "release": release,
        "expected": len(expected),
        "counts": {s: len(items) for s, items in groups.items()},
        "all_recorded_pass": len(groups["pass"]) == len(expected),
        "outstanding": {s: groups[s] for s in ("fail", "pending", "missing")},
        "qualification": "Examiner-reported checklist only; not accuracy certification",
    }


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("init", "check"))
    parser.add_argument("csv_path", help="Private worksheet outside the repository")
    parser.add_argument("--release", required=True, help="Full tested commit SHA")
    parser.add_argument("--condition", action="append", required=True,
                        help="Repeat for each planned condition")
    args = parser.parse_args(argv)
    try:
        if args.action == "init":
            rows = template(args.release, args.condition)
            with open(args.csv_path, "x", newline="", encoding="utf-8") as target:
                writer = csv.DictWriter(target, fieldnames=FIELDS)
                writer.writeheader()
                writer.writerows(rows)
            return 0
        with open(args.csv_path, newline="", encoding="utf-8-sig") as source:
            reader = csv.DictReader(source)
            if tuple(reader.fieldnames or ()) != FIELDS:
                raise ValueError("Invalid worksheet header")
            report = summarize(reader, args.release, args.condition)
        print(json.dumps(report, indent=2))
        return 0 if report["all_recorded_pass"] else 1
    except (ValueError, OSError, csv.Error) as exc:
        parser.exit(2, f"Worksheet error: {exc}\n")


if __name__ == "__main__":
    raise SystemExit(main())
