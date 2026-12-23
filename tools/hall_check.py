"""Check a private digital Hall bench trace without connecting to a live session."""
import argparse
import csv
from pathlib import Path

from backend.pedals import PedalAdapter


def check(stream, active_level):
    if active_level not in (0, 1):
        raise ValueError("Specify digital active level 0 or 1.")
    rows = csv.reader(stream)
    if next(rows, []) != ["ms", "brake", "clutch"]:
        raise ValueError("Expected CSV columns ms,brake,clutch.")
    events = []
    adapter = PedalAdapter(lambda p, down, *_: events.append((p, down)),
                           clock=lambda: ms * 1_000_000)
    previous = None
    pending = {}
    for row in rows:
        if len(row) != 3 or not row[0].isascii() or not row[0].isdigit() or any(
                bit not in ("0", "1") for bit in row[1:]):
            raise ValueError("Use integer milliseconds and binary levels.")
        ms = int(row[0])
        if previous is not None and not 0 < ms - previous <= 40:
            raise ValueError("Samples must advance by 1 to 40 ms.")
        for pedal, bit in zip(("brake", "clutch"), row[1:]):
            down = int(bit) == active_level
            if previous is None and down:
                raise ValueError("Begin with both pedals released.")
            if pedal not in pending or pending[pedal][0] != down:
                pending[pedal] = down, ms
            if ms - pending[pedal][1] >= 80:
                adapter.submit(pedal, down, "bench_trace")
        previous = ms
    if not pending or any(down or previous - since < 80 for down, since in pending.values()):
        raise ValueError("End with both pedals released for at least 80 ms.")
    if events != [("brake", True), ("brake", False), ("clutch", True), ("clutch", False)]:
        raise ValueError("Expected one brake cycle followed by one clutch cycle.")
    return events


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("trace", type=Path)
    parser.add_argument("--active-level", required=True, type=int, choices=[0, 1])
    args = parser.parse_args()
    try:
        with args.trace.open(encoding="utf-8-sig", newline="") as stream:
            check(stream, args.active_level)
    except (ValueError, OSError, csv.Error) as exc:
        parser.error(str(exc))
    print("Trace passed. One brake cycle and one clutch cycle. No live hardware or session tested.")


if __name__ == "__main__":
    main()
