# Frontend V2 software qualification

Backend support commit `3a3bb4c` and frontend integration commit `e54ff4c` build on `0571cc4`. The test server used a new temporary database, locally generated geometric JPEGs and a synthetic candidate. The Windows examiner's real runtime and camera sources were not used.

| Check | Observed result |
|---|---|
| Windows backend suite | 70 tests passed, including zone validation, running-session rejection and persistence through restart |
| Frontend suite | 16 tests passed, including image/observation matching, visibility deadlines, cabin-event categorization and intersecting filters |
| Production build | Vite 6.4.6 completed; 293,317 bytes of JavaScript and 21,495 bytes of CSS. Gzip at level 9 measured 88,661 and 5,980 bytes respectively. Baseline JavaScript was 268,131 bytes and 81,731 bytes gzipped |
| Edge browser matrix | All eight pages at 1366×768, 1920×1080, 1280×720 and 390×844; no page exceptions or document-level horizontal overflow |
| Keyboard and fullscreen | Escape canceled deletion; monitoring fullscreen and evidence fullscreen worked; the challenge action fit at all three desktop sizes |
| Record workflows | Candidate selection, consent gating and rejection of a faceless capture; session start, pause, resume and confirmed end; simulated brake; evidence details, image zoom, session filter and both report downloads |
| Settings and error handling | Valid normalized rectangle saved, invalid rectangle rejected, unsaved-navigation dialog canceled, existing camera preview displayed, failed history request retried successfully |
| Access and freshness | HTTP 401 cleared the examiner workspace. A separate browser-only socket fixture lost its verified indicator at expiry without a new snapshot. Neither fixture created a positive biometric result in the database |
| Before/after review | 32 baseline and 32 upgraded captures, one per page and viewport. Baseline camera images were unavailable. V2 frames are visibly labeled synthetic |

## Measured browser behavior

Each viewport used a new authenticated browser context in the same test server. Initial time runs from navigation until the live indicator appeared. Navigation measures a Playwright click through presence of the destination heading. It includes automation overhead. The short monitoring sample counted React commits via the development-tools hook and DOM changes to displayed JPEG URLs. Browser heap is sampled before and after the workflow without forcing garbage collection.

| Viewport | Initial live, ms | Page navigation range, ms | WebSockets | Monitoring sample, ms | React commits | Displayed JPEG changes, driver / cabin | JS heap, start → end, bytes |
|---|---:|---:|---:|---:|---:|---:|---:|
| 1366×768 | 1,575 | 39–255 | 1 | 1,414 | 16 | 5 / 4 | 3,535,059 → 8,606,048 |
| 1920×1080 | 292 | 30–158 | 1 | 1,409 | 18 | 5 / 5 | 3,492,986 → 8,726,433 |
| 1280×720 | 272 | 42–146 | 1 | 1,402 | 19 | 5 / 5 | 3,707,054 → 8,808,993 |
| 390×844 | 256 | 51–93 | 1 | 1,403 | 18 | 4 / 5 | 3,697,187 → 9,466,404 |

The first viewport included additional failure-path tests. These samples describe the exercised browser and workload. Long-term memory stability, physical camera throughput, recognition accuracy, PAD and optical synchronization require separate evaluation. Dependency pins and runtime dependencies did not change.

## Reproduce

Run the backend and frontend commands from FINAL_DEMO_GUIDE.md. After building the dashboard, run `.\.venv\Scripts\python.exe tests\browser_audit.py` with the installed Edge browser. The harness generates temporary synthetic records, runs the interaction matrix, and writes updated screenshots and measurements under `.test-tmp/v2-after`. Use CHECKPOINT_VERIFICATION.md for independent checkpoint custody and docs/PHYSICAL_ACCEPTANCE.md for participant trials.
