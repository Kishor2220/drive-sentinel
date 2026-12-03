# Milestone 2 test report

## Added deterministic regressions

- A blocked worker is closed on shutdown and no replacement worker is spawned.
- Letterboxed preview coordinate mapping converts canvas drags to normalized source ROI values.
- Existing optical percentile and cue-transition tests continue to use a monotonic clock.

## Local execution status

Focused regression execution passed: 10 tests covering worker lifecycle, source validation, concurrent fake feeds, stale handling, optical cue math and letterboxed ROI mapping. Frontend tests passed (4 tests) and the production Vite bundle rebuilt successfully.

The native synthetic MJPEG test remains environment-sensitive in this sandbox and must be rerun on the target Windows laptop. The full venv test run could not create SQLite files in the sandbox's protected temporary directory (`sqlite3.OperationalError: unable to open database file`), not because of an application assertion.

These are environment limitations, not evidence of successful hardware validation.
