"""Opt-in optical command-to-camera-receipt test. No photos or videos are saved."""
import argparse
from collections import deque
import json
import math
import os
import random
import statistics
import threading
import time


def summarize_ns(delays_ns):
    """Return measured milliseconds. p95 uses the nearest-rank definition."""
    values = sorted(delays_ns)
    if not values or any(not isinstance(v, int) or v < 0 for v in values):
        raise ValueError("At least one nonnegative integer delay is required.")
    return {
        "samples": len(values),
        "min_ms": values[0] / 1_000_000,
        "median_ms": statistics.median(values) / 1_000_000,
        "p95_ms": values[math.ceil(0.95 * len(values)) - 1] / 1_000_000,
        "max_ms": values[-1] / 1_000_000,
    }


def displayed_image_box(image_size, canvas_size):
    """Letterbox an image in a canvas: x, y, displayed width and height."""
    iw, ih = image_size
    cw, ch = canvas_size
    if min(iw, ih, cw, ch) <= 0:
        return 0, 0, 0, 0
    scale = min(cw / iw, ch / ih)
    w, h = max(1, round(iw * scale)), max(1, round(ih * scale))
    return (cw - w) // 2, (ch - h) // 2, w, h


def canvas_box_to_roi(start, end, image_box, minimum=10):
    """Map a drag inside a letterboxed preview to a normalized source ROI."""
    ox, oy, w, h = image_box
    if not w or not h:
        return None
    x1, x2 = sorted((max(ox, min(ox + w, start[0])), max(ox, min(ox + w, end[0]))))
    y1, y2 = sorted((max(oy, min(oy + h, start[1])), max(oy, min(oy + h, end[1]))))
    if x2 - x1 < minimum or y2 - y1 < minimum:
        return None
    return ((x1 - ox) / w, (y1 - oy) / h, (x2 - ox) / w, (y2 - oy) / h)


class CueDetector:
    """Require two consecutive frames showing a new cue; use the first receipt."""
    def __init__(self):
        self.cue = None
        self.command_ns = 0
        self.first_ns = None

    def arm(self, cue, command_ns):
        self.cue, self.command_ns = cue, command_ns
        self.first_ns = None

    def consume(self, color, receipt_ns):
        if receipt_ns < self.command_ns:
            return None
        if color != self.cue:
            self.first_ns = None
            return None
        if self.first_ns is None:
            self.first_ns = receipt_ns
            return None
        if receipt_ns <= self.first_ns:
            return None
        return self.first_ns - self.command_ns


def classify_roi(bgr):
    """Recognize strongly green or magenta pixels in a manually selected patch."""
    if bgr.size == 0:
        return None
    blue, green, red = bgr.mean(axis=(0, 1))
    if green > 85 and green > 1.6 * max(blue, red):
        return "green"
    if min(blue, red) > 70 and min(blue, red) > 1.5 * green:
        return "magenta"
    return None


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("camera", choices=("driver", "cabin"))
    parser.add_argument("--trials", type=int, default=20, help="number of cue changes (5 to 60)")
    parser.add_argument("--output", help="write calibration results as JSON")
    args = parser.parse_args(argv)
    if not 5 <= args.trials <= 60:
        parser.error("choose 5 to 60 trials")

    import base64
    import tkinter as tk
    from tkinter import messagebox
    import cv2
    import numpy as np
    from backend.cameras import CameraHub

    other = "CABIN_CAMERA" if args.camera == "driver" else "DRIVER_CAMERA"
    os.environ[other] = "off"
    selected = f"{args.camera.upper()}_CAMERA"
    if os.environ.get(selected, "0" if args.camera == "driver" else "off").lower() == "off":
        parser.error(f"set {selected} before running the diagnostic")

    root = tk.Tk()
    root.title(f"Drive Sentinel camera latency: {args.camera}")
    root.geometry("980x520")
    root.minsize(825, 440)
    tk.Label(root, text="Aim the camera at the colored panel. Drag a box INSIDE that panel in the live preview.").pack(pady=(12, 2))
    tk.Label(root, text="No images are recorded. Use only a stationary, consenting test setup.").pack(pady=(0, 10))
    body = tk.Frame(root)
    body.pack(fill="both", expand=True, padx=14)
    cue_panel = tk.Frame(body, bg="#00ff00", width=320)
    cue_panel.pack(side="left", fill="both", expand=True, padx=(0, 14))
    preview = tk.Canvas(body, bg="#222222", width=480, height=328, highlightthickness=0)
    preview.pack(side="right", fill="both", expand=True)
    controls = tk.Frame(root)
    controls.pack(fill="x", padx=14, pady=12)
    status = tk.StringVar(value="Waiting for camera frames...")
    tk.Label(controls, textvariable=status, anchor="w", justify="left", wraplength=670).pack(side="left", fill="x", expand=True)

    frame_lock = threading.Lock()
    frames = deque(maxlen=32)
    roi = None
    drag_start = None
    image_box = (0, 0, 0, 0)
    preview_photo = None
    color = "green"
    phase = "idle"
    measured = []
    missed = 0
    trial = 0
    generation = 0
    deadline = 0
    detector = CueDetector()

    def on_frame(frame):
        if frame.camera == args.camera:
            with frame_lock:
                frames.append(frame)

    def draw_box():
        preview.delete("selection")
        ox, oy, w, h = image_box
        if roi and w and h:
            preview.create_rectangle(ox + roi[0]*w, oy + roi[1]*h, ox + roi[2]*w, oy + roi[3]*h,
                                     outline="#fff600", width=2, tags="selection")

    def start_box(event):
        nonlocal drag_start
        if phase == "idle" and image_box[2] and image_box[3]:
            drag_start = event.x, event.y

    def drag_box(event):
        if drag_start is None or phase != "idle":
            return
        preview.delete("drag")
        preview.create_rectangle(*drag_start, event.x, event.y, outline="#fff600", width=2, dash=(4, 2), tags="drag")

    def end_box(event):
        nonlocal roi, drag_start
        if drag_start is None or phase != "idle":
            return
        candidate = canvas_box_to_roi(drag_start, (event.x, event.y), image_box)
        drag_start = None
        preview.delete("drag")
        if candidate is None:
            status.set("Choose a box at least 10 × 10 pixels, inside the colored panel.")
            return
        roi = candidate
        draw_box()
        status.set("Selection ready. Click Start and keep the camera and panel still.")
        button.configure(state="normal")

    def set_cue(next_color, current_phase):
        nonlocal color, phase, deadline
        color, phase = next_color, current_phase
        command = time.monotonic_ns()
        detector.arm(color, command)
        cue_panel.configure(bg="#00ff00" if color == "green" else "#ff00ff")
        deadline = command + 3_000_000_000

    def finish(reason=None):
        nonlocal phase
        phase = "idle"
        button.configure(state="normal")
        observed = None
        if measured:
            result = summarize_ns(measured)
            observed = (f"{result['samples']}/{trial} detected; median {result['median_ms']:.1f} ms; "
                        f"p95 {result['p95_ms']:.1f} ms; max {result['max_ms']:.1f} ms. "
                        f"{missed} missed.")
        message = " ".join(x for x in (reason, observed) if x)
        status.set(message or "No cue detected. Adjust the framing and selection.")
        print("Optical command → camera frame receipt:", message or "No cue detected.")
        print("Includes display/render and frame cadence; not a sensor timestamp or inter-camera accuracy.")
        if args.output:
            report = {"camera": args.camera, "attempted_trials": trial, "successful_trials": len(measured),
                      "missed_trials": missed, "calibrated_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
                      "time_basis": "monotonic command-to-backend-frame-receipt",
                      "limitations": "Includes display/render and camera cadence; not a sensor timestamp or synchronization proof."}
            if measured:
                report.update(summarize_ns(measured))
            with open(args.output, "w", encoding="utf-8") as fp:
                json.dump(report, fp, indent=2)

    def next_trial(marker):
        nonlocal trial
        if marker != generation or phase != "gap":
            return
        if trial >= args.trials:
            finish()
            return
        trial += 1
        status.set(f"Optical trial {trial}/{args.trials} · keep camera pointed at the panel.")
        set_cue("magenta" if color == "green" else "green", "trial")

    def schedule_next():
        nonlocal phase
        phase = "gap"
        marker = generation
        root.after(random.randint(700, 1350), lambda: next_trial(marker))

    def begin():
        nonlocal generation, trial, missed
        if roi is None or phase != "idle":
            return
        generation += 1
        trial, missed = 0, 0
        measured.clear()
        button.configure(state="disabled")
        status.set("Checking that the selected area sees the green reference panel...")
        set_cue("green", "baseline")

    preview.bind("<ButtonPress-1>", start_box)
    preview.bind("<B1-Motion>", drag_box)
    preview.bind("<ButtonRelease-1>", end_box)
    button = tk.Button(controls, text="Start optical test", command=begin, state="disabled")
    button.pack(side="right")
    def clear_selection():
        nonlocal roi
        roi = None
        button.configure(state="disabled")
        draw_box()
        status.set("Selection cleared. Drag a new box inside the colored panel.")
    tk.Button(controls, text="Clear selection", command=clear_selection).pack(side="right", padx=(0, 8))
    def use_center_selection():
        nonlocal roi
        if phase != "idle" or not image_box[2] or not image_box[3]:
            status.set("Wait for a live frame before choosing the centre region.")
            return
        if not messagebox.askyesno("Use centre region", "Use the centre 30% of the camera image? Confirm it is entirely inside the coloured panel."):
            return
        roi = (.35, .35, .65, .65)
        draw_box()
        button.configure(state="normal")
        status.set("Centre selection confirmed. Click Start only if it covers the coloured panel.")
    tk.Button(controls, text="Use centre region…", command=use_center_selection).pack(side="right", padx=(0, 8))

    def update():
        nonlocal image_box, preview_photo, missed
        with frame_lock:
            pending = tuple(frames)
            frames.clear()
        latest = None
        for frame in pending:
            image = cv2.imdecode(np.frombuffer(frame.jpeg, dtype=np.uint8), cv2.IMREAD_COLOR)
            if image is None:
                continue
            latest = image
            if phase not in ("baseline", "trial") or roi is None or frame.received_ns > deadline:
                continue
            h, w = image.shape[:2]
            patch = image[int(roi[1]*h):int(roi[3]*h), int(roi[0]*w):int(roi[2]*w)]
            delay = detector.consume(classify_roi(patch), frame.received_ns)
            if delay is not None:
                if phase == "trial":
                    measured.append(delay)
                schedule_next()
        if latest is not None:
            h, w = latest.shape[:2]
            image_box = displayed_image_box((w, h), (max(1, preview.winfo_width()), max(1, preview.winfo_height())))
            _, _, dw, dh = image_box
            resized = cv2.resize(latest, (dw, dh))
            ok, png = cv2.imencode(".png", resized)
            if ok:
                preview_photo = tk.PhotoImage(data=base64.b64encode(png.tobytes()).decode("ascii"))
                preview.delete("frame")
                preview.create_image(image_box[0], image_box[1], anchor="nw", image=preview_photo, tags="frame")
                draw_box()
            if roi is None:
                status.set("Drag a box around the middle of the colored panel in the preview.")
        if phase in ("baseline", "trial") and time.monotonic_ns() > deadline:
            if phase == "baseline":
                finish("Green reference not detected. Reposition the camera or redraw the box.")
            else:
                missed += 1
                # A missed edge breaks the alternating baseline: don't count a later stale edge.
                finish("A cue timed out. Recheck camera position and stream; restart before comparing metrics.")
        root.after(30, update)

    hub = CameraHub.from_env()
    try:
        hub.start(on_frame)
        root.after(100, update)
        root.mainloop()
    finally:
        hub.stop()


if __name__ == "__main__":
    main()
