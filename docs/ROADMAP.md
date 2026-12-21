# Milestones and acceptance gates

| Scope | Status | Gate before calling it done |
|---|---|---|
| M1. Integrated dashboard foundation | Implemented | From the browser: start, simulate both pedals, pause/resume, end, view the report and verify it survives refresh. Automated clock, persistence, WebSocket and tampering tests pass. |
| M2. Dual cameras and timestamp-linked evidence | Implemented; physical verification pending | Connect webcam and Android through a local adapter, handle drop/reconnect, measure alignment with a shared visual cue, show uncertainty and open the evidence at an event time. |
| M3. Identity, continuous verification and basic liveness | Software implemented; physical validation pending | Local YuNet/SFace one-to-one comparison, candidate consent/deletion, reset-safe continuous identity, and a 20-second advisory blink/head-turn challenge are integrated and tested. Real participant and presentation-attack evaluation remains required. |
| M4. MediaPipe instructor-zone alerts | Software implemented; physical validation pending | Local consecutive-frame cabin-zone monitoring is integrated with explicitly uncertain ownership. A stationary mock evaluation of reach/non-reach behavior remains required. |
| M5. PostgreSQL and completed examiner workflow | Software implemented; local PostgreSQL exercise pending | Completed, signed, integrity-valid reports can be idempotently replicated to an optional PostgreSQL instance. SQLite remains authoritative; a user-provided local DSN and exercise are still required. |
| M6. Integrated Windows + Android demo | Software complete; physical validation pending | Windows launch scripts, local dashboard, dual-camera resilience, calibration procedure and reports are present. The physical rehearsal and measured results remain a required acceptance gate. |

## Next on your equipment

Run [M2 on Windows](WINDOWS_M2.md). Verify the built-in webcam and Android phone separately, then together. Use the optical test on the actual hardware and report the measured values rather than assuming a timing figure. The development environment has no access to your webcam or Android. Budget stays ₹0 additional.

## Synchronized evidence acceptance replay (synthetic)

- Session A: cabin frame at 2,980 ms, simulated brake at 3,000 ms, webcam frame at 3,040 ms. Expected signed offsets: −20 and +40 ms.
- The cabin frame arrives 190 ms after its capture. It fills the existing event without adding a second brake row.
- Brake at 6,000 ms with only a nearby frame in Session B: show missing after the window is closed. Receipt-only frames do not get inferred capture times.
- Feed the frames back in different arrival orders and get the same final matches. This tests the matcher, not physical clock accuracy.

## PostgreSQL replica qualification

The optional replica remains subordinate to the signed SQLite ledger. Repeated synchronization of identical events is idempotent; a differing stored event for the same ID is rejected and the transaction rolls back. Existing conflicting records are not automatically overwritten or deleted. Investigate and preserve the conflicting replica separately before attempting recovery.

The PostgreSQL integration suite uses synthetic signed SQLite sessions and creates a unique temporary schema per test. GitHub Actions provisions a disposable PostgreSQL 17 service. To repeat the suite locally, create a dedicated disposable database (not your real replica), install the optional driver, and set only the test DSN in a private shell:

```powershell
.\.venv\Scripts\python.exe -m pip install "psycopg[binary]>=3.2,<4"
$env:DRIVE_SENTINEL_TEST_POSTGRES_DSN = 'YOUR_DISPOSABLE_TEST_DSN'
.\.venv\Scripts\python.exe -m unittest discover -s tests -p test_postgres_integration.py -v
Remove-Item Env:DRIVE_SENTINEL_TEST_POSTGRES_DSN
```

The test database role must be permitted to create schemas. With no test DSN, the integration tests explicitly skip. A successful CI run qualifies these synthetic cases on the CI service only; target Windows PostgreSQL setup and physical acceptance remain pending.
