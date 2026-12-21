"""Offline, consented stationary-camera benchmark; not a driving-test decision."""
import argparse
import csv
import hashlib
import json
from math import isfinite
from pathlib import Path
from statistics import median
from time import perf_counter

FIELDS = ("frame", "timestamp_ms", "driver_hands", "instructor_hands")
ROLES = ("driver", "instructor", "uncertain")


def read_labels(path):
    root = Path(path).resolve().parent
    rows, seen, previous = [], set(), -1
    with open(path, newline="", encoding="utf-8-sig") as source:
        reader = csv.DictReader(source)
        if tuple(reader.fieldnames or ()) != FIELDS:
            raise ValueError("Invalid label header")
        for row in reader:
            if set(row) != set(FIELDS) or any(not isinstance(v, str) for v in row.values()):
                raise ValueError("Malformed row")
            name = row["frame"]
            stamp, driver, instructor = (int(row[k]) for k in FIELDS[1:])
            if (not name or Path(name).name != name or "/" in name or chr(92) in name
                    or Path(name).suffix.lower() not in {".jpg", ".jpeg"}
                    or name in seen or stamp <= previous or stamp < 0
                    or not 0 <= driver <= 2 or not 0 <= instructor <= 2):
                raise ValueError("Invalid frame name, order, timestamp or hand count")
            frame = (root / name).resolve()
            if frame.parent != root or not frame.is_file():
                raise ValueError("Frame must be a local JPEG in the label directory")
            rows.append((frame, stamp, driver, instructor))
            seen.add(name)
            previous = stamp
    if not rows:
        raise ValueError("Empty label set")
    return rows


def checksum(path):
    with open(path, "rb") as source:
        return hashlib.file_digest(source, "sha256").hexdigest()


def pinned(path, expected):
    path = Path(path).resolve()
    if path.suffix.lower() != ".onnx" or not path.is_file() or checksum(path) != expected.lower():
        raise ValueError("A local ONNX file matching its supplied SHA-256 is required")
    return str(path)


def counts(roles):
    return {r: roles.count(r) for r in ROLES}


def wholebody_observation(points, scores, width, height, driver_side, threshold=.5):
    """COCO-WholeBody 133 layout, pixel coordinates, no OpenPose conversion.

    Hand visibility is an experimental keypoint-quality proxy, not a calibrated
    detector confidence. Ambiguous/missing seat assignment remains unknown.
    """
    if driver_side not in {"left", "right"} or width <= 0 or height <= 0:
        raise ValueError("Invalid image geometry or calibrated side")
    if len(points) != len(scores) or any(len(p) != 133 or len(s) != 133 for p, s in zip(points, scores)):
        raise ValueError("Expected COCO-WholeBody 133 keypoints and scores")

    def visible(p, s, i):
        x, y = p[i]
        return isfinite(float(s[i])) and s[i] >= threshold and 0 <= x < width and 0 <= y < height

    centers = [(p[5][0]+p[6][0])/2/width if all(visible(p,s,i) for i in (5,6)) else None
               for p,s in zip(points,scores)]
    separated = (len(centers) == 2 and all(c is not None for c in centers)
                 and min(centers) < .45 and max(centers) > .55)
    roles = []
    for p,s,center in zip(points,scores,centers):
        role = "uncertain"
        if separated:
            side = "left" if center < .5 else "right"
            role = "driver" if side == driver_side else "instructor"
        for first, body_wrist in ((91,9),(112,10)):
            if visible(p,s,first) and sum(visible(p,s,i) for i in range(first,first+21)) >= 12:
                # Require body wrist and hand root to agree before assigning seat.
                a,b = p[first],p[body_wrist]
                consistent = visible(p,s,body_wrist) and (((a[0]-b[0])/width)**2 +
                             ((a[1]-b[1])/height)**2)**.5 <= .08
                roles.append(role if consistent else "uncertain")
    return counts(roles)


def summarize(results):
    total = len(results)
    available = [r for r in results if r["pred"] is not None]
    exact = sum(sum(r["pred"].values()) == sum(r["truth"]) for r in available)
    assigned = [r for r in available if r["pred"]["uncertain"] == 0]
    seat_exact = sum((r["pred"]["driver"],r["pred"]["instructor"]) == r["truth"] for r in assigned)
    latencies = [r["ms"] for r in available]
    steady = [r["ms"] for i,r in enumerate(results) if i and r["pred"] is not None]
    return {"frames":total, "available_frames":len(available),
            "unavailable_frames":total-len(available),
            "exact_visible_count":{"correct":exact,"denominator":total},
            "exact_seat_counts":{"correct":seat_exact,"denominator":total},
            "fully_assigned_frames":len(assigned),
            "uncertain_hand_observations":sum(r["pred"]["uncertain"] for r in available),
            "median_processing_ms":median(latencies) if latencies else None,
            "median_after_first_frame_ms":median(steady) if steady else None}


class MediaPipeBaseline:
    def __init__(self, side):
        from backend.landmarks import MediaPipeTasks
        self.tasks = MediaPipeTasks()
        self.tasks.driver_side = side
        if not self.tasks.pose_path:
            raise ValueError("Provision the optional MediaPipe pose model for comparison")
        self.hashes = {"hand":checksum(self.tasks.hand_model), "pose":checksum(self.tasks.pose_path)}

    def observe(self, data, stamp):
        from backend.cabin_pose import associate
        hands = self.tasks.hands(data,stamp).hand_landmarks
        poses = self.tasks.cabin_poses(data,stamp)
        return counts(associate(hands,poses,self.tasks.driver_side))

    def close(self):
        self.tasks.close()


class WholebodyCandidate:
    def __init__(self, args):
        from rtmlib import Wholebody
        self.side = args.driver_side
        det, pose = pinned(args.det,args.det_sha256), pinned(args.pose,args.pose_sha256)
        self.hashes = {"det":checksum(det),"pose":checksum(pose)}
        self.model = Wholebody(det=det,det_input_size=(args.det_size,args.det_size),
                               pose=pose,pose_input_size=(args.pose_width,args.pose_height),
                               to_openpose=False,backend="onnxruntime",device="cpu")

    def observe(self, data, stamp):
        import cv2
        import numpy as np
        image = cv2.imdecode(np.frombuffer(data,dtype=np.uint8),cv2.IMREAD_COLOR)
        if image is None:
            raise ValueError("Invalid JPEG")
        boxes = self.model.det_model(image)
        if len(boxes) == 0:
            return counts([])
        points,scores = self.model.pose_model(image,bboxes=boxes)
        return wholebody_observation(points,scores,image.shape[1],image.shape[0],self.side)

    def close(self):
        pass


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("labels")
    parser.add_argument("--engine",choices=("mediapipe","wholebody"),required=True)
    parser.add_argument("--driver-side",choices=("left","right"),required=True)
    parser.add_argument("--lighting-enhancement", choices=("off", "adaptive"), default="off",
                        help="Experimental dim-frame preprocessing; never changes live evidence")
    parser.add_argument("--det")
    parser.add_argument("--det-sha256")
    parser.add_argument("--pose")
    parser.add_argument("--pose-sha256")
    parser.add_argument("--det-size",type=int,default=416)
    parser.add_argument("--pose-width",type=int,default=192)
    parser.add_argument("--pose-height",type=int,default=256)
    args = parser.parse_args(argv)
    if args.engine == "wholebody" and not all((args.det,args.det_sha256,args.pose,args.pose_sha256)):
        parser.error("Supply both local ONNX files and SHA-256 values")
    rows = read_labels(args.labels)
    dataset = hashlib.sha256()
    started = perf_counter()
    engine = MediaPipeBaseline(args.driver_side) if args.engine == "mediapipe" else WholebodyCandidate(args)
    init_ms = (perf_counter()-started)*1000
    results = []
    errors = {}
    enhancement_frames = 0
    try:
        for frame,stamp,driver,instructor in rows:
            data = frame.read_bytes()
            dataset.update(json.dumps([stamp,driver,instructor,hashlib.sha256(data).hexdigest()]).encode())
            started = perf_counter()
            try:
                if args.lighting_enhancement == "adaptive":
                    from backend.lighting import enhance_for_replay
                    inference_data = enhance_for_replay(data)
                    enhancement_frames += int(inference_data != data)
                else:
                    inference_data = data
                pred = engine.observe(inference_data,stamp)
            except Exception as exc:
                name = type(exc).__name__
                errors[name] = errors.get(name,0)+1
                pred = None
            results.append({"pred":pred,"truth":(driver,instructor),"ms":(perf_counter()-started)*1000})
    finally:
        engine.close()
    report = summarize(results)
    report.update(engine=args.engine,driver_side=args.driver_side,dataset_sha256=dataset.hexdigest(),
                  model_sha256=engine.hashes,initialization_ms=init_ms,error_types=errors,
                  lighting_enhancement=args.lighting_enhancement,enhanced_frames=enhancement_frames,
                  qualification="Recorded frame experiment; no live FPS or physical-contact claim")
    print(json.dumps(report,indent=2,allow_nan=False))
    return 1 if report["unavailable_frames"] else 0


if __name__ == "__main__":
    raise SystemExit(main())
