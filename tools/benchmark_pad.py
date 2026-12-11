"""Measure local Camera 1 PAD inference; no frames are saved."""
from __future__ import annotations
import argparse, sys, time, tracemalloc
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parents[1]))
from backend.identity import OpenCVIdentity
from backend.presentation import PresentationAttackDetector

parser = argparse.ArgumentParser()
parser.add_argument("image", type=Path)
parser.add_argument("--runs", type=int, default=12)
args = parser.parse_args()
jpeg = args.image.read_bytes(); identity = OpenCVIdentity(); inspection = identity.inspect_jpeg(jpeg)
if len(inspection["faces"]) != 1: raise SystemExit("Benchmark image must contain exactly one YuNet face.")
box = [float(value) for value in inspection["faces"][0][:4]]; detector = PresentationAttackDetector(interval_s=0, samples=2)
tracemalloc.start(); detector.observe(jpeg, box)
started = time.perf_counter()
for _ in range(args.runs): status = detector.observe(jpeg, box)
elapsed = (time.perf_counter() - started) / args.runs * 1000
_, peak = tracemalloc.get_traced_memory()
print({"runs":args.runs, "mean_ms":round(elapsed,2), "python_peak_bytes":peak, "state":status["state"], "models":status.get("models")})
