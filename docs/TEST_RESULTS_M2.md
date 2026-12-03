# Milestone 2 verification

Validated on Linux, Python 3.12, OpenCV 5.1.0 and headless Chromium. Windows x64 Python 3.13 dependency wheels resolved and downloaded; this does not constitute a Windows run.

| Check | Result |
|---|---|
| Python automated suite | **20 passed**. Covers Milestone 1, replay, two OpenCV workers, reconnect and stale-feed removal, event links, session boundaries, persisted evidence, evidence tampering, and optical math. |
| Frontend unit tests and production build | **4 passed**; Vite production bundle built. |
| Browser camera integration | **Passed**, using real native OpenCV acquisition from two local synthetic MJPEG streams. Both views rendered, only cabin was disconnected and recovered, evidence persisted in the signed report after reload; 390 px layout checked. |
| Milestone 1 browser regression | **Passed**, including two-tab WebSocket, both pedals, controls, history, and signed verification while cameras are disabled. |
| Milestone 1 data continuity | **Passed**. Created a signed session with the delivered Milestone 1 code, opened its SQLite database and signing key with Milestone 2, verified the original report, then started a new session. |
| Physical Windows webcam and Android, optical timing | **Not verified**. No device metrics or physical accuracy results are included. Use the Windows hardware procedure. |

Run the Python suite from the release's inner folder:

    python -m unittest discover -s tests -v

Optional full browser camera test (uses a temporary database, **requires port 8000 free**, needs Playwright and Chromium locally):

    python -m pip install playwright
    python -m playwright install chromium
    python -m tests.browser_camera_smoke

The fixture streams exist only in test code. The dashboard does not substitute them for actual camera feeds.
