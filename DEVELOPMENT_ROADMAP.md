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

## Active

- [ ] M4/M5 end-to-end real-camera regressions (physical validation pending; synthetic coverage remains to expand).

## Queued

- [ ] M7 bounded central event processing and expanded evidence metadata.
- [ ] M8 optional PostgreSQL synchronization/migrations and idempotent replay.
- [ ] M9 expanded integrity/audit verification.
- [ ] M10 dashboard completion.
- [ ] M11 JSON/PDF reports.
- [ ] M12 scripts, documentation, test expansion, package, final ZIP.

## Physical validation (does not block software work)

- [ ] Validate real YuNet/SFace enrollment and authentication with consenting participants.
- [ ] Measure driver/cabin latency and uncertainty using the optical procedure.
- [ ] Validate liveness challenges and cabin-zone behavior with a stationary mock setup.
