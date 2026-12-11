# Continuation notes

Last verified GitHub Actions run: `48820207124` for `f5524b0`, with backend and frontend jobs succeeding. The subsequent Camera 2/evidence commit is `da51b05`; verify its run before presenting this build.

Current implementation includes continuous identity, multi-step liveness, verified MiniFASNet PAD, face/session-bound unified verification, configurable Cabin-camera hand zones, debounced simulated pedals, signed evidence links, PDF/JSON reports, and optional PostgreSQL replication.

Software tasks are reconciled in `DEVELOPMENT_ROADMAP.md`. Remaining work is external physical validation, Cabin-camera zone calibration, and optional PostgreSQL connectivity with user-managed credentials. Do not represent those checks as completed in software documentation.

Model cache: `%LOCALAPPDATA%\\DriveSentinel\\models`; YuNet and SFace are checksum-verified and ignored by Git.
