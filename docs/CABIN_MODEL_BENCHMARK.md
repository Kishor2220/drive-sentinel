# Camera 2 model comparison — stationary prototype only

Preserve Camera 1 and the current live MediaPipe pipeline. Do not deploy a new
model based on published COCO scores alone. RTMW is a person-associated
whole-body candidate: https://arxiv.org/abs/2407.08634 and
https://github.com/Tau-J/rtmlib. DWPose is another 133-point candidate for the same
replay adapter. Model names, artifacts, hashes and package versions must be
recorded independently; the evaluator does not identify a model from its name.

## Mount and footage

Use a parked rig, explicit participant consent, and an examiner-held private
directory outside the checkout. The proposed initial Camera 2 position is high,
left of the driver, near the mirror, facing both occupants and controls. Try a
30–40 degree downward angle and adjust until both shoulder pairs, elbows,
wrists, wheel and gear area are visible. Record actual angle, raw image
orientation, distance, light, seat position and mount. The angles are starting
points, not validated optimal settings. Use a short secure cradle on a suitable
approved surface, not fabric headlining; avoid vision, mirror and airbag areas.
Do not conduct a moving-vehicle trial. A suction cup is not crash-proof.

Capture sequences of ordinary steering, reaching from either seat, zero to four
visible hands, overlapping wrists, partial occlusion and changing light.
Select ordered JPEG frames from each clip at known timestamps. Keep identical
frames and labels for both engines. Create labels.csv in the private JPEG
directory, with independently labelled visible hand counts (not hidden hands):

```csv
frame,timestamp_ms,driver_hands,instructor_hands
frame001.jpg,0,2,0
frame002.jpg,100,2,1
```

These rows are format examples only. Use separate calibration/tuning and held-out
evaluation clips and repeat across different consenting occupants. Never upload
participant frames or labels to GitHub. Include uncertain ground truth only in
a separately documented dataset; the count benchmark requires known counts.

## Run

From the checkout root with the verified hand cache and optional pose model
configured as in PHYSICAL_ACCEPTANCE.md, run the baseline in the existing venv:

```powershell
.\.venv\Scripts\python.exe -m tools.cabin_benchmark D:\PrivateCabin\labels.csv --engine mediapipe --driver-side right
```

The image side is an example, not the vehicle steering side; calibrate it.

Use a separate Python 3.11 environment for RTMLib, to avoid changing the live
server's OpenCV dependencies. Install a reviewed RTMLib version and dependencies
from https://pypi.org/project/rtmlib/ and retain the dependency lock/freeze.
Provision local trusted ONNX detector and 133-point pose weights from the
upstream model sources before disconnecting from the Internet. Check licensing,
record full SHA-256 values, and use only local ONNX files. Start with a lightweight
416-square YOLOX detector and 192-wide by 256-high RTMW candidate; match the
actual model input dimensions. Do not pass URLs or allow automatic model
downloads. Repeat with DWPose as a separate model artifact if available.

```powershell
python -m tools.cabin_benchmark D:\PrivateCabin\labels.csv --engine wholebody --driver-side right --det D:\PrivateModels\det.onnx --det-sha256 YOUR_DET_SHA256 --pose D:\PrivateModels\pose.onnx --pose-sha256 YOUR_POSE_SHA256
```

Repeat on the same laptop, with the same driver-side calibration and dataset
digest. The adapter uses the RTMLib detector then per-person pose predictions,
without converting to OpenPose layout. It counts a hand only when its root and
at least 12 of 21 hand landmarks meet the fixed visibility proxy. It requires
separated shoulder centers and body-to-hand wrist consistency to label a
provisional seat. The MediaPipe comparison uses frame-level pose association,
not the live temporal alert policy. These are different visibility mechanisms:
record thresholds, tune only on the calibration split and report held-out
results unchanged.

The report includes exact visible hand count and exact per-seat count, both
divided by all labelled frames; missing observations and abstentions cannot
silently improve these rates. Per-seat count agreement is not proof of exact
individual hand identity. It also records model and dataset hashes, median
processing time (including first-frame effects), and a separate median after
the first frame. It does not measure end-to-end dual-camera FPS, CPU/RAM,
physical touch, intervention recall, or false alert rate. Those need separate
time-labelled reach/non-reach trials and live-system measurements.

No model is selected until real held-out results show an improvement and
acceptable resource use. This tool is experimental, not a certified examiner.
The optional ONNX packages, actual model inference and real cabin footage have
not been exercised by the synthetic unit tests. Keep the release on MediaPipe.
