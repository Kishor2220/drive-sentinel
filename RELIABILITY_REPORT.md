# Offline prototype release qualification

Implementation commit `b723656` builds on `235489f`. The current software qualification includes 68 backend tests, 12 frontend tests, a production Vite build and an authenticated Edge check of all eight pages at 1366×768 and 1920×1080. Browser interactions exercised start, pause, resume, end, simulated brake, evidence selection, report downloads and required-check feedback with cameras disabled. The Windows ACL provisioning script also succeeded in a disposable directory.

## Measured synthetic workload

The soak uses two in-process 320×240 changing JPEG streams, independent producer threads, real application callbacks, temporary SQLite storage, WebSocket reconnects and two concurrent report requests per finalized session. It exercises the installed detector and hand pipeline. The images contain geometric shapes. The workload supplies no enrolled participant or tracked driver face, so these figures cannot measure full identity, PAD or liveness inference throughput.

| Measurement | Initial baseline | Repeat with revised frame checks and task cleanup |
|---|---:|---:|
| Elapsed time | 300.37 s | 180.70 s |
| Signed sessions / linked images | 209 / 820 | 246 / 958 |
| Driver / cabin frames | 913 / 884 | 1,028 / 1,011 |
| Driver / cabin FPS | 3.04 / 2.94 | 5.69 / 5.59 |
| Driver / cabin simulated disconnects | 20 / 19 | 22 / 22 |
| Process CPU (100% = one core) | 34.97% | 76.55% |
| Working set, first / peak / last sample, bytes | 247029760 / 261533696 / 260612096 | 248164352 / 261894144 / 259817472 |
| Working set growth, first to last | 13582336 bytes | 11653120 bytes |
| Python threads before / peak / after | 1 / 7 / 2 | 1 / 7 / 1 |
| Multiprocessing children at sample points | 0 | 0 |
| Sampled peak buffered frames / pending requests | 9 / 2 | 8 / 2 |
| Final database and sidecar bytes | 8973936 | 9989816 |
| HTTP requests / p95 response latency | 1672 / 70.22 ms | 1968 / 69.18 ms |

An additional run requested 300 seconds and recorded 1060.59 seconds of elapsed time, 21 finalized sessions and 82 linked images. It experienced a large timing gap of undetermined cause. Use the other runs for throughput comparisons. Sampling can miss short-lived peaks. The in-process producers exclude native camera acquisition processes. These runs establish neither a long-term memory bound nor physical frame rates.

For an overnight synthetic exercise, run `.\.venv\Scripts\python.exe -m tools.soak --seconds 28800` in a private checkout with sufficient free storage. The harness checks signatures and cleanup and prints measurements on exit.

## Fault and trust checks

- A real SQLite page-count limit produced SQLITE_FULL; a read-only transaction and simulated evidence-write errors left the durable session retryable. A separate writer lock covered contention. No physical volume was filled.
- Abrupt child-process exit rolled back an unfinished transaction. Startup recovered the session paused and resolved pending evidence requests as missing. A corrupted fixture exposed a Windows connection-handle leak during failed initialization; the corrected initialization closes the connection before propagating the error.
- An existing ledger with a missing signing key now stops startup. The offline verifier successfully checked the retained anchor without the local private key. Fixtures covered missing sessions, truncation, record modification, substituted databases, invalid manifest signatures and an incorrect trusted fingerprint.
- Newly created Windows keys and vectors use DPAPI. Legacy records keep their original representation. ACL, backup and credential-rotation assumptions are documented in FINAL_DEMO_GUIDE.md.
- Readiness checks cover model hashes, fresh camera feeds, signing key, SQLite, storage reserve, authenticated access, WebSocket subscribers, candidate selection and zones. Optical calibration is optional and clearly identified. Pre-test readiness is a point-in-time observation.
- The pinned Python requirements scan and frontend lockfile scan each returned zero known advisories in the packages scanned. The Python scan covered direct pins.

## Remaining qualification

Follow docs/PHYSICAL_ACCEPTANCE.md for participant accuracy, photo/video presentations, cabin ownership uncertainty, mounting, lighting and measured optical timing. AI_EVALUATION_GUIDE.md specifies trial labels and denominators. Local reports alone cannot detect coherent rollback. Independently retain the intended manifest and key fingerprint as described in CHECKPOINT_VERIFICATION.md.

MediaPipe emitted failed Clearcut connection diagnostics during synthetic runs. They establish attempted SDK communication and do not establish payload contents. Use an Internet-isolated camera LAN or disconnected USB setup for strict offline evaluation. Real PostgreSQL deployment, full-camera endurance and physical media-failure recovery require target-environment validation.
