# Drive Sentinel

A local examiner dashboard for **stationary mock driving tests**. Two cameras support driver identity checks and review of possible instructor reaches. The classroom demo uses simulated brake and clutch buttons. The examiner reviews the evidence and makes the decision.

**New teammate or AI assistant?** Start with the [project handoff](docs/PROJECT_HANDOFF.md) and [contributor guide](AGENTS.md). They cover the frozen scope, fresh checkout, classroom rehearsal, code map, verified software checks and finish line. For the active Plan B work, check [PR #1](https://github.com/Kishor2220/drive-sentinel/pull/1) and its current checks. Release measurements below describe earlier builds.

Start with [the Windows examiner runbook](FINAL_DEMO_GUIDE.md), [release measurements](RELIABILITY_REPORT.md), and [independent checkpoint verification](CHECKPOINT_VERIFICATION.md).

## Project at a glance

The engineering challenge is to preserve reviewable event evidence when a camera feed drops out, while recording and reporting a session locally.

- **Event pipeline:** FastAPI, SQLite and WebSocket updates; simulated brake/clutch events use a shared host clock.
- **Evidence pipeline:** OpenCV camera acquisition, nearest receipt-time frames, explicit missing-frame status, and Ed25519-signed audit checkpoints.
- **Recorded software qualification:** 68 backend tests, 12 frontend tests and a production Vite build, as documented in the [release report](RELIABILITY_REPORT.md). Synthetic workloads and disabled-camera browser checks are not physical hardware or biometric validation.

**[Try the browser walkthrough](https://kishor2220.github.io/#projects) · [Run a standalone timing example](https://github.com/Kishor2220/Kishor2220/blob/main/examples/sync.py) · [Read the release qualification](RELIABILITY_REPORT.md)**

## Examiner console

The redesigned local console uses a persistent command-center sidebar with Overview, Live Monitoring, Candidates, Test Sessions, Evidence & Alerts, Reports, System Health, and Settings. It keeps one local WebSocket connection while navigating between pages. Live Monitoring presents both real camera feeds, session controls, advisory identity/liveness/intervention state, a compact audit timeline, and simulated pedal inputs without implying that any input is physical detection.

## Run on Windows

1. Extract the ZIP. Open the **`drive-sentinel` folder inside the extracted folder** in VS Code and open a PowerShell terminal.
2. Run `Test-Path .\requirements.txt`. It must say **True**. If it says **False** and you see a `drive-sentinel` subfolder, run `Set-Location .\drive-sentinel` and check again.
3. Follow [Windows camera setup](docs/WINDOWS_M2.md) to install dependencies, choose USB or private Wi-Fi for the Android phone, and open **http://127.0.0.1:8000**. The ZIP contains the built dashboard, so you don't need Node.js to run it.

On startup, the local console prompts for HTTP Basic authentication. Use the username `examiner` and the password in `.runtime/examiner-password.txt` (or your configured data directory). The password changes on each server restart. Launch with `.\start.ps1` from this checkout. Restrict the runtime directory to your Windows account.

## What this prototype includes

- Independent camera acquisition for the laptop webcam and an Android camera supplied as a USB webcam or private Wi-Fi MJPEG stream. Both display in the same dashboard. A missing feed shows its status, not a substitute image.
- The server records when OpenCV receives each frame, using the same host clock as the pedal events. The camera sensor's original frame time and physical uncertainty are **unknown unless supported by actual measurement**. The displayed backend-receipt-to-browser-decode metric is not physical sensor latency.
- During a running session, press Brake or Clutch and select the resulting timeline event to inspect available camera frames. Receipt-time evidence is approximate, not proof of simultaneous capture. Check the historical report after ending the session.
- Streams, biometric templates, evidence and audit records remain local. A consenting candidate can be selected for advisory one-to-one driver monitoring. The dashboard shows the current identity state, similarity, consecutive observations, and confirmation gate; it never makes a pass/fail decision.
- Changing the selected candidate, deleting that candidate, or losing a fresh driver-camera frame clears any prior identity confirmation. Identity state transitions during a running session are recorded once in its signed audit timeline, rather than once per camera frame.
- Camera, face-model, liveness, and hand-intervention behavior remains advisory. This software has **not** passed physical camera or facial-authentication validation; perform the checklist in the Windows documentation before relying on it in a demonstration.

## Liveness challenge

Select **Start new liveness challenge** in the dashboard. The locally randomized two-step sequence uses **Blink your eyes** and **Turn your head**, together with a live 20-second countdown, state, response progress, face/camera availability, and landmark processing rate. Blink scoring requires an open → closed → open sequence using normalized eye aspect ratio; head-turn scoring uses the nose location relative to the eye corners, not an absolute screen coordinate. Start, completion, and timeout are advisory audit events during an active session. Completed remains visible until another challenge or session reset.

Camera 1 also runs a local verified MiniFASNet presentation-attack ensemble on the tracked, expanded driver-face crop. Its result is bound to the candidate, session, and face track, and stale results cannot renew unified verification. PAD and liveness are not certified and have not passed physical replay/print validation. Missing faces or a disconnected driver camera continue the countdown so a challenge cannot remain pending indefinitely.

## Milestone 1 still works

Start, pause, resume, and end sessions. The elapsed clock freezes during pause. Brake and clutch remain **simulated**. Session events persist in SQLite and broadcast over WebSocket. An end-of-session Ed25519 checkpoint signs the SHA-256 chain head. Examiner reports are for review.

**Button → FastAPI → SQLite → WebSocket → dashboard.** The server clocks and saves the action before updating the browser. **Camera → OpenCV → local dashboard** is a separate path; the evidence link compares timestamps when a pedal event occurs.

## Project map

| Path | Responsibility |
|---|---|
| `backend/app.py` | FastAPI routes and WebSocket snapshots |
| `backend/store.py` | Session clock, SQLite, reports and log integrity |
| `backend/cameras.py` | OpenCV camera acquisition and health |
| `backend/evidence.py` | Frame time normalization and signed pedal evidence |
| `backend/sync.py` | Milestone 1 timestamp replay helper |
| `tools/measure_camera_latency.py` | Optional local screen-cue timing tool |
| `ui/` | React, Tailwind and Vite dashboard |
| `tests/` | Automated API, camera integration and audit tests |
| `docs/` | Windows setup, architecture, roadmap and verification |

Run automated tests from this folder with `.\.venv\Scripts\python.exe -m unittest discover -s tests -v`. If you edit the frontend, install Node.js 22 or later, then run `npm --prefix ui ci` and `npm --prefix ui run build`. Restart the Python server after rebuilding. From a bare Git checkout, build the frontend before starting it.

## Data handling

Use a stationary mock setup and obtain everyone's consent before starting the server, which can start capture before a session begins. Local runtime files are under `.runtime/` by default and ignored by Git. Keep ledgers, signing keys, and retained camera evidence out of Git, cloud sync, and shared folders. The application is **tamper-evident, not tamper-proof**. Control of the signing key or deletion of the entire database is outside its local integrity guarantee.

See the [user manual](docs/USER_MANUAL.md), [troubleshooting guide](docs/TROUBLESHOOTING.md), [architecture](docs/ARCHITECTURE.md), [acceptance report](docs/ACCEPTANCE_REPORT.md), and [hardware checklist](docs/HARDWARE_VALIDATION.md).

## Start a private GitHub repository (optional)

From the project directory: `git init -b main`, `git add .`, then `git commit -m "Build Drive Sentinel camera integration"`. Inspect staged files first. Create an empty **private** repository in GitHub and use its displayed push instructions. No participant data or runtime files belong in Git.
