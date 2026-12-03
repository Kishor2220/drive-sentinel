# Continuation notes

Last verified GitHub Actions run: `47094741310` (backend and frontend success).

Current implementation: continuous driver identity monitoring is wired to an explicitly selected enrolled candidate with bounded sampling and advisory smoothing. It still needs persistent identity-event audit records and an end-to-end camera-hub regression before it can be checked off.

Next task: add persisted identity events, then basic liveness challenge state machine. For cabin hand detection, first verify a CPU-compatible MediaPipe distribution/model source for the project Python version; do not introduce a fake detector.

Model cache: `%LOCALAPPDATA%\\DriveSentinel\\models`; YuNet and SFace are checksum-verified and ignored by Git.
