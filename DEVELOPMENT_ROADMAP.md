# Development roadmap

Status is updated only after code, tests, commit, push, and hosted CI verification.

## Completed

- [x] M1/M2 session ledger, dual-camera evidence, integrity reports, WebSocket lifecycle.
- [x] M3 local candidate enrollment/authentication API and dashboard controls.
- [x] Verified YuNet/SFace model manifest, checksum validation, retrying local cache downloader.

## Active

- [ ] M4 continuous driver identity: selected candidate, bounded frame sampling, smoothing, persisted advisory events and dashboard status. End-to-end camera-hub regression remains.

## Queued

- [ ] M4 basic liveness challenge-response with documented limitations.
- [ ] M5 CPU cabin hand detection, calibrated zones, advisory intrusion events and review flow.
- [ ] M6 pedal adapter interface, press/release debounce and intervention correlation.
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
