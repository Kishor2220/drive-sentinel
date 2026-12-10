# Camera 1 security hardening

Updated: 2026-12-10. This document applies only to the driver/laptop camera;
it does not alter Cabin Camera 2 monitoring.

## Root cause

The earlier prototype recorded a YuNet/SFace match and a completed MediaPipe
action challenge as independent advisory facts. A completed challenge had no
candidate/session/face freshness binding. It could therefore remain displayed
after a face change, and neither a static image identity match nor a video
replay was prevented from appearing persuasive to an examiner. MediaPipe had
also been configured to emit one face only, so a partly visible second face
could be absent from the active-liveness path.

## Presentation-attack decision

The integration defines a local, CPU-only MiniFASNet-compatible ONNX adapter
with temporal aggregation (four samples, live/print/replay classes) rather
than trusting one frame. It accepts a model only when a local SHA-256 supplied
by the deployment matches the cached binary. The existing downloader remains
the required atomic, retrying promotion path for any approved artifact.

MiniFASNet was evaluated because the upstream Silent-Face-Anti-Spoofing source
is Apache-2.0, documents 80x80 CPU-class models, and targets print and display
attacks. However, its public release does not offer a stable HTTPS artifact
with independently verifiable checksum suitable for this repository's pinned
downloader. No binary is therefore silently downloaded or bundled. This is an
intentional security choice: Camera 1 reports `unavailable` and cannot become
`fully_verified` until the operator installs a reviewed, checksummed ONNX
artifact via `DRIVE_SENTINEL_PAD_MODEL` and `DRIVE_SENTINEL_PAD_SHA256`.

This does not claim that MiniFASNet defeats replay. Its upstream documentation
also limits RGB PAD to complete, near-frontal camera faces and warns that
camera/scene robustness varies. It is an advisory screening layer, never a
certified anti-spoofing or automated decision.

## Verification contract

`fully_verified` now requires, within one running session:

1. a consecutively confirmed SFace identity match;
2. temporal PAD state `live` from the verified local model;
3. a completed active challenge bound to that session; and
4. a non-expired verification lease (30 seconds).

Candidate selection, mismatch/uncertainty, stale/disconnected camera, PAD
unavailability or suspected spoof, session restart/end, or lease expiry all
invalidate the lease. Challenges may begin only in a running session with
currently confirmed identity and PAD `live`. Terminal liveness audit events
remain de-duplicated by challenge identifier and terminal state.

## Limits and deployment action

The deployed PAD model still needs a consented, device-specific physical test
set covering printed photo, phone photo, and replay video. It must never be
calibrated by lowering identity thresholds. Deepfakes, injected camera streams,
masks, occluded/partial faces, and pose beyond model limits remain unresolved
risks. Until an approved artifact and physical validation are available,
unavailable PAD is expected and blocks full verification.
