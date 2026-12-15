# Development roadmap

Status is updated only after code, tests, commit, push, and hosted CI verification.

## Completed

- [x] M1/M2 session ledger, dual-camera evidence, integrity reports, WebSocket lifecycle.
- [x] M3 local candidate enrollment/authentication API and dashboard controls.
- [x] Verified YuNet/SFace model manifest, checksum validation, retrying local cache downloader.
- [x] MediaPipe Face/Hand task model manifest and lazy CPU task adapter.
- [x] M4 bounded continuous identity, advisory liveness state machine (20-second countdown, normalized blink and relative head-turn checks), session-scoped audit, candidate-change reset, stale-camera reset, and readable dashboard status.
- [x] M5 advisory cabin hand-zone detection with consecutive-frame confirmation and explicit uncertain ownership.
- [x] Camera 2 monitoring refinement: validated named normalized monitoring zones, landmark-level intersection, and deduplicated session audit transitions without per-frame biometric logging.
- [x] M6 debounced simulated pedal adapter integrated with evidence association.
- [x] Camera 1 security hardening: face-zone continuity tracking, candidate/session/track-bound MiniFASNet PAD, multi-step liveness, and a short-lived unified advisory verification lease.
- [x] Camera 1 freshness hardening: PAD cache invalidates across a candidate, session, or face-track change; stale PAD observations cannot renew verification; suspicious or unavailable PAD invalidates an in-progress liveness challenge.

## Completed software scope

- [x] M7 bounded local event processing, evidence metadata, and calibration-aware receipt/capture estimates.
- [x] M8 optional PostgreSQL event replication, idempotent upserts, and refusal of running or unverified reports.
- [x] M9 signed-chain, checkpoint, evidence-tamper, crash-recovery, and report integrity checks.
- [x] M10 unified React dashboard with candidate selection, identity/liveness diagnostics, camera panels, event viewer, and advisory labels.
- [x] M11 JSON and locally generated PDF examiner reports with signed integrity status.
- [x] M12 Windows launch scripts, documentation, automated regression coverage, build verification, and package workflow.

## Pending external validation

- [ ] M4/M5 real-camera and liveness regressions on the target hardware.
- [ ] Camera 1 PAD replay/print-attack validation using the installed model and the target driver camera. Software checks are advisory and do not establish physical replay protection.
- [ ] Optional local PostgreSQL connectivity exercise using user-managed credentials.

## Physical validation (does not block software work)

- [ ] Validate real YuNet/SFace enrollment and authentication with consenting participants.
- [ ] Measure driver/cabin latency and uncertainty using the optical procedure.
- [ ] Validate liveness challenges and cabin-zone behavior with a stationary mock setup.
- [ ] Calibrate each Cabin-camera monitoring zone and validate intended/benign hand movements on the target mounting position.
- [ ] Exercise PostgreSQL report synchronization against a protected, user-managed local database.

## December security review

- [x] Review PAD input against pinned source, harden lease freshness, local access, HTTP camera transport and release inputs.
- [x] Add isolated authorization, model, concurrency and storage fault regressions.
- [x] Synthetic dual-stream soak, independent checkpoints, readiness checks, offline evaluation tools and storage-fault regressions (RELIABILITY_REPORT.md).
- [ ] Complete target-device measurements and participant trials in docs/PHYSICAL_ACCEPTANCE.md.

## Frontend V2 release

- [x] Map examiner features to authenticated backend capabilities and document the design system.
- [x] Integrate the eight-page console, frame-bound overlays, verification expiry, historical record inspection, readiness and persistent camera zones.
- [x] Complete software regressions, the four-viewport Edge interaction matrix, review screenshots, production build, hosted CI and extracted Windows release validation. NEXT_STEPS.md records the release commit and checksums.
