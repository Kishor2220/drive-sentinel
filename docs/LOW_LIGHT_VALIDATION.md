# Lighting robustness — stationary prototype

Camera 1 and Camera 2 now assess the original JPEG's sampled luminance
before running their advisory inference. Camera 1 additionally checks the
detected driver-face region. Full-frame luminance is not a lux measurement,
does not locate every dark hand, and can be dominated by background or glare.
A normal exposure status does NOT prove usable face or hand detail.

The initial heuristic uses a 160 x 120 grayscale thumbnail. It rejects
extreme darkness (90th percentile below 25 or >= 85% of samples <= 12),
overexposure (10th percentile above 235 or >= 85% >= 243), or combined
extreme clipping (>= 90% of samples at either extreme). A dim / bright
warning is less severe and does not itself block inference. These are
experimental 8-bit image thresholds, not validated performance criteria.
Existing model quality and matching thresholds are unchanged.

When rejected, prior driver face, identity, PAD and liveness assertions
are cleared; the verification lease ends and fresh observations and a new
challenge are required. Cabin tracking and pose/hand overlays are cleared;
hand count is unknown, not zero. Original valid JPEG frames remain eligible
for the existing timestamped evidence pipeline; no enhancement replaces
them. A corrupt, duplicate, or stale frame remains subject to frame guard
rejection, and does not produce fresh lighting observations.

## Offline enhancement comparison (experimental)

Do not change the live security/model inputs based on synthetic images.
A bounded gamma + limited CLAHE luminance transform is exposed ONLY in the
offline cabin benchmark. Non-dim and severely clipped frames are unchanged.
Both arms use the original dataset SHA-256, labels, model weights and calibrated
driver side; preprocessing time is included in the timing for the adaptive arm.

Run the existing benchmark per docs/CABIN_MODEL_BENCHMARK.md, once with
`--lighting-enhancement off` and once with `--lighting-enhancement adaptive`.
Retain both reports privately. They record the arm and the number of enhanced
frames, including any subsequent inference failures. Compare counts,
seat-count agreement, abstentions, and time using separate held-out data.
There is no evidence yet that this transform improves actual hand detection.
It is intentionally NOT applied to PAD, liveness, face recognition or live
cabins; changes to model inputs need physical validation, including spoof trials.

## Physical verification protocol

Parked vehicle or stationary mock rig only. Same consented participants,
mounts, camera settings, distance and enrollment, with anonymized local records.
Test daylight, soft indoor light, dim cabin, side shadows, backlit windows
and severe darkness (a stationary controlled trial only). Avoid bright visible
lights aimed toward a driver; don't improvise near-infrared emitters or
attempt to use this prototype while driving.

Record camera status, lighting warning, raw frame availability, matched /
uncertain / mismatch results, PAD and liveness outcomes, hand count against
visible-hand ground truth, per-seat uncertainty and timing. Include recovery
after light returns, genuine and consenting print/replay trials, and false
alerts. Do not lower face similarity or PAD thresholds to increase acceptance.
Mark poor-quality frames unavailable rather than inferring fraud or claiming
absence. Do not use an automated RTO pass/fail decision.

Acceptance requires real repeated trials across conditions and participants.
The synthetic tests establish policy behavior only. If darkness is a
requirement beyond the capability of the RGB sensors, investigate automotive
RGB-IR/NIR camera hardware and models validated for the sensor modality.
