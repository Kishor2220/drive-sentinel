# Examiner user manual

## Start locally

Run `./setup.ps1` once, then `./start.ps1` from PowerShell and open `http://127.0.0.1:8000`. The server deliberately binds only to the local laptop.

## Configure and inspect

Use **Camera configuration** to set the driver source to a webcam index (for example `0`) and the cabin source to `off` or a private-LAN HTTP MJPEG address. URLs with credentials, non-private addresses, file paths, and duplicate sources are rejected. Use **System health** to inspect local camera status, model availability, database storage, WebSocket clients, and whether PostgreSQL is configured; no secret is displayed.

Use the persistent left navigation to move between Overview, Live Monitoring, Candidates, Test Sessions, Evidence & Alerts, Reports, System Health, and Settings. Navigation changes the local view only; it does not create a second WebSocket or camera worker.

## Session workflow

1. Enroll a consenting candidate and select them for driver monitoring.
2. Start a session. Identity, liveness and cabin alerts remain advisory.
3. Use only the clearly labeled simulated pedal controls in a stationary demonstration.
4. End the session, check integrity, then open its report from filtered session history.
5. Download the signed-report JSON or a local PDF summary. Neither report makes a pass/fail decision.

## Demonstration mode

Pedal controls are simulation inputs. Camera evidence is receipt-time linked and may be missing or approximate. Do not present a simulation, a liveness completion, an identity match, or a hand-zone alert as a physical driving-test decision.
