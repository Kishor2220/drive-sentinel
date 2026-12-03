# Milestone 1 verification

Tested in a Linux development environment with Python 3.12 and Chromium; Windows hardware verification is pending.

| Check | Result |
|---|---|
| Backend automated suite | 9 passed: elapsed clock, pause/resume, session recovery, HTTP lifecycle, WebSocket updates, SQLite persistence, signature rejection after rehashing, and four synthetic timing replay cases. |
| Frontend utilities | 2 passed: clock formatting and same-origin evidence URL acceptance. |
| Production frontend build | Passed. |
| Full browser smoke test | Passed at 390 CSS pixels: start, brake and clutch in one tab reflected in a second tab, pause/resume, end, signed integrity, report after refresh, no horizontal overflow. |
| Webcam, Android, biometric models, PostgreSQL | Not implemented in this milestone; no real synchronization accuracy measured. |

Run `python -m unittest discover -s tests -v` and `node --test ui/src/api.test.js`. Optional full browser test: with the application running on an empty temporary data folder, install Playwright in a test environment (`python -m pip install playwright` and `python -m playwright install chromium`) then run `python tests/browser_smoke.py`. This test writes demo data to the configured test server. Do not point it at participant records.
