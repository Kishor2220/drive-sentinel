# Camera 1 security hardening

Updated: 2026-12-11. This document applies only to the driver/laptop camera;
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

The installed integration is an ensemble of the two pretrained checkpoints in
the official MiniVision Silent-Face-Anti-Spoofing repository at revision
`b6d5f04ad78778917853b25c778acef6d5626d15`, under its Apache-2.0 license.
The source checkpoints are 80x80 BGR MiniFASNetV2 and MiniFASNetV1SE models.
They were downloaded from that pinned Git revision, SHA-256 calculated locally,
then converted locally to fixed-shape ONNX and checked against PyTorch logits.

| Artifact | SHA-256 | Meaning |
| --- | --- | --- |
| MiniFASNetV2 `.pth` | `a5eb02e1843f19b5386b953cc4c9f011c3f985d0ee2bb9819eea9a142099bec0` | Locally calculated from upstream Git blob |
| MiniFASNetV1SE `.pth` | `84ee1d37d96894d5e82de5a57df044ef80a58be2b218b5ed7cdfd875ec2f5990` | Locally calculated from upstream Git blob |
| MiniFASNetV2 `.onnx` | `070ec0dfd84b73194fdccfed798929ff14a68a5bc4eb97bd08303a113712814f` | Locally generated, parity delta ≤ `1.67e-6` |
| MiniFASNetV1SE `.onnx` | `545d9c879aeb650a784afe6954be754925525bb4ccde6a156e860c7f8ab7afb0` | Locally generated, parity delta ≤ `6.56e-7` |

The upstream demo explicitly identifies output class **1** as real. It does
not specify print/replay meanings for classes 0 and 2; Drive Sentinel therefore
combines those classes into `suspected_spoof` and never labels either subtype.
Each model receives its own upstream-compatible expanded crop (2.7x or 4.0x),
converted BGR uint8 to CHW float32 in the original 0–255 range, and the application aggregates four
observations before a live/spoof outcome. Configuration and hashes are stored
without credentials in local runtime configuration and models remain in the
external Drive Sentinel cache.

This does not claim that MiniFASNet defeats replay. Its upstream documentation
also limits RGB PAD to complete, near-frontal camera faces and warns that
camera/scene robustness varies. It is an advisory screening layer, never a
certified anti-spoofing or automated decision.

## Verification contract

`fully_verified` now requires, within one running session:

1. a consecutively confirmed SFace identity match;
2. temporal PAD state `live` from the verified local model;
3. a completed active challenge bound to that session; and
4. a non-expired verification lease (30 seconds), with a challenge that cannot
   be reused after expiry.

Candidate selection, mismatch/uncertainty, stale/disconnected camera, PAD
unavailability or suspected spoof, session restart/end, face-track change,
multiple faces, or lease expiry all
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
## Freshness and continuity safeguards

Every PAD result is bound to the selected candidate, active session, and tracked driver face. A cached score is discarded when any of those bindings changes. Unified advisory verification accepts a live PAD observation only while it is less than two seconds old. A driver-face substitution, an ambiguous driver-zone assignment, camera loss, suspected spoofing, or unavailable PAD invalidates a current liveness challenge and prevents a previous challenge from renewing a verification lease.
