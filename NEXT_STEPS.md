# Physical evaluation handoff

Use FINAL_DEMO_GUIDE.md for startup and readiness, docs/PHYSICAL_ACCEPTANCE.md for the stationary trials and AI_EVALUATION_GUIDE.md for measurement. Keep physical results pending until observed. Export the final session manifest using CHECKPOINT_VERIFICATION.md and retain its fingerprint and digest independently. RELIABILITY_REPORT.md records the software tests, soak workload, limitations and recovery cases. A larger repeated-participant study, overnight target-machine soak and live PostgreSQL deployment still require local evaluation.

Frontend V2 is the examiner interface for this handoff. Follow FRONTEND_TEST_REPORT.md for the tested software configuration and FINAL_DEMO_GUIDE.md for operator steps. Use the physical checklist to record real target-machine results, including overlay alignment versus camera mounting, liveness, PAD and cabin-zone observations.

## Frontend V2 release receipt

The Windows release contains source commit `6d5107e9932bf3ba0f23bb7428ad1bbb86d3ca25`. The frontend and Windows Python 3.11 and 3.13 jobs passed in [run 49349916268](https://github.com/Kishor2220/drive-sentinel/actions/runs/49349916268).

| Local distribution file | Size in bytes | SHA-256 |
|---|---:|---|
| Drive-Sentinel-Frontend-V2-6d5107e.zip | 306335 | `61749ddbc4954718f5b0b6b3973e91f614b4f4dddbf87155dc599cb576adbbe3` |
| Drive-Sentinel-V2-Screenshot-Review-6d5107e.zip | 4582983 | `7cacc87ad76b14de1574efb1ecf06c048642e9e244626ab721c349d6003ec0ea` |

The release archive passed CRC and exclusion checks. All 128 tracked files matched Git blobs, and all three production dashboard files matched the tested build. In a fresh extraction with disposable data, the application served authenticated assets, issued a WebSocket ticket, reported missing prerequisites, accepted valid zones, rejected zone changes during a running session, recorded a simulated brake event and produced signed JSON and PDF reports. The offline verifier validated the finalized session against its exported manifest. Its fingerprint matched the hash of the report public key.

The separate review archive contains 32 baseline and 32 upgraded screenshots plus browser measurements. Each PNG passed decoding and viewport-dimension checks. The remaining operator work is stationary physical evaluation under docs/PHYSICAL_ACCEPTANCE.md and optional target-environment PostgreSQL and endurance qualification.
