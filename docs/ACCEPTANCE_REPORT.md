# Software acceptance report

Updated: 2026-12-11

## Implemented and automated

- Local FastAPI/React command-center dashboard with persistent navigation, one WebSocket connection, signed SQLite audit chain, candidate/session/evidence/report/health/settings pages, JSON/PDF export, and clearly labeled simulated brake/clutch controls.
- Independent driver/cabin camera workers with stale-feed handling and bounded, receipt-time camera evidence linked to simulated pedal events. Calibrated capture estimates remain opt-in and visibly labeled as estimates.
- Local consented candidate enrollment, one-to-one authentication, reset-safe continuous identity status, and dashboard candidate selection. Face templates and runtime data remain local.
- Twenty-second advisory liveness state machine with visible challenge text, countdown, diagnostics, normalised eye-aspect-ratio open/closed/open blink response, relative landmark head-turn response, and signed start/completion/timeout events.
- Local MediaPipe cabin hand-zone monitor with validated named regions, consecutive-frame confirmation and deduplicated signed session audit transitions; debounced simulated pedal adapter; verified model manifest/cache downloader; and optional idempotent PostgreSQL replica for completed, integrity-valid reports.
- Camera 1 MiniFASNet PAD results are candidate/session/face-track bound and freshness-limited. A face substitution, ambiguous assignment, camera loss, suspicious PAD result, or unavailable PAD invalidates in-progress liveness. These are software safeguards only.

## Automated evidence

The December 11 regression suite contained 46 Python tests and 12 frontend tests. See ../RELIABILITY_REPORT.md for current acceptance results. It covers session integrity, camera worker lifecycle, evidence persistence/tampering, WebSocket teardown, continuous identity lifecycle, liveness state transitions, candidate controls, calibration math/replay, optional sync validation, dashboard navigation, control guards, safe API error messages, Camera 1 PAD-unavailable fail-closed behavior, PAD freshness, session-bound verification expiry, randomized multi-step ordering, driver-zone ambiguity/substitution handling, and named Cabin-zone ownership-uncertain alerts. The production Vite dashboard is built from `ui/` during verification and by GitHub Actions.

## Physical validation status

Not completed in this repository: real webcam/Android streams, participant biometric enrollment/authentication, real blink/head-turn responses, cabin intrusion behavior, optical latency measurement, and PostgreSQL connectivity with a user-controlled DSN. These checks require the target equipment, explicit consent where applicable, and/or credentials. See `HARDWARE_VALIDATION.md` and `WINDOWS_M2.md`.

Browser-based visual inspection was performed with Playwright driving the locally installed Microsoft Edge at 1366x768 and 1920x1080. All eight dashboard pages loaded without page errors or horizontal overflow; review screenshots are generated under the ignored `.test-tmp/ui-screenshots/` directory. This is a software layout check only, not validation of physical cameras or detections.

## Limitations

All identity, PAD, liveness, hand-zone, timing, and pedal results remain advisory. The application does not make an automated pass/fail or intervention determination. Receipt time is not a sensor timestamp, calibration is not synchronization proof, and neither liveness nor PAD has passed the required physical replay/print validation.
