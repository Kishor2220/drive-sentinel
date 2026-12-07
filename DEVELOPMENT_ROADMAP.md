# Development roadmap

Status is updated only after code, tests, commit, push, and hosted CI verification.

## Completed

- [x] M1/M2 session ledger, dual-camera evidence, integrity reports, WebSocket lifecycle.
- [x] M3 local candidate enrollment/authentication API and dashboard controls.
- [x] Verified YuNet/SFace model manifest, checksum validation, retrying local cache downloader.
- [x] MediaPipe Face/Hand task model manifest and lazy CPU task adapter.
- [x] M4 bounded continuous identity, advisory liveness state machine (20-second countdown, normalized blink and relative head-turn checks), session-scoped audit, candidate-change reset, stale-camera reset, and readable dashboard status.
- [x] M5 advisory cabin hand-zone detection with consecutive-frame confirmation and explicit uncertain ownership.
- [x] M6 debounced simulated pedal adapter integrated with evidence association.

## Completed software scope

- [x] M7 bounded local event processing, evidence metadata, and calibration-aware receipt/capture estimates.
- [x] M8 optional PostgreSQL event replication, idempotent upserts, and refusal of running or unverified reports.
- [x] M9 signed-chain, checkpoint, evidence-tamper, crash-recovery, and report integrity checks.
- [x] M10 unified React dashboard with candidate selection, identity/liveness diagnostics, camera panels, event viewer, and advisory labels.
- [x] M11 JSON examiner reports and local signed integrity status. PDF output is deliberately not generated because the authoritative JSON report avoids an unverified rendering layer.
- [x] M12 Windows launch scripts, documentation, automated regression coverage, build verification, and package workflow.

## Pending external validation

- [ ] M4/M5 real-camera and liveness regressions on the target hardware.
- [ ] Optional local PostgreSQL connectivity exercise using user-managed credentials.

## Physical validation (does not block software work)

- [ ] Validate real YuNet/SFace enrollment and authentication with consenting participants.
- [ ] Measure driver/cabin latency and uncertainty using the optical procedure.
- [ ] Validate liveness challenges and cabin-zone behavior with a stationary mock setup.
- [ ] Exercise PostgreSQL report synchronization against a protected, user-managed local database.
