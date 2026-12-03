# Continuation notes

Last verified GitHub Actions run: `47095544778` (backend and frontend success).

Current implementation: continuous driver identity monitoring is wired to an explicitly selected enrolled candidate with bounded sampling, advisory smoothing, and persisted identity-event audit records. It still needs an end-to-end camera-hub regression before it can be checked off.

Next task: add basic liveness challenge state machine backed by real facial landmarks. MediaPipe `0.10.35` has a Windows x86-64 Python 3.13 wheel, but its task model must be pinned with an official URL and checksum before adding it to the verified downloader. Then build cabin hand detection from the equivalent pinned local model; do not introduce a fake detector.

Model cache: `%LOCALAPPDATA%\\DriveSentinel\\models`; YuNet and SFace are checksum-verified and ignored by Git.
