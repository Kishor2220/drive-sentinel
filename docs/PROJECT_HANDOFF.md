# Drive Sentinel — project handoff

**The goal is to give an examiner a reliable way to review who sat in the driver seat and whether an instructor might have helped during a stationary mock driving test.** Show the evidence behind each observation. The examiner makes the decision.

**Scope is frozen.** Finish one working, zero-budget classroom demonstration with an existing Windows laptop and Android phone. No additional purchases, cloud service or new features are required. The prototype has no approval for use in real licensing decisions.

[Resume work](#resume-work) · [Classroom setup](#classroom-setup) · [Rehearsal](#rehearsal) · [How it works](#how-it-works) · [Verification](#verification) · [Finish line](#finish-line)

## Resume work

A new assistant can start with this request.

> Read AGENTS.md and docs/PROJECT_HANDOFF.md on the current Drive Sentinel Plan B branch. Check PR #1, the latest commit and its GitHub Actions results. Summarize the goal, what works and what is still unverified. Continue from the first unresolved item within my request. Keep the classroom scope frozen and preserve existing work.

The active work at this snapshot is [PR #1](https://github.com/Kishor2220/drive-sentinel/pull/1), `Kishor2220/drive-sentinel`, branch `feature/physical-acceptance-tracker` targeting `main`. An older release ZIP or a checkout of `main` may lack this work. If the PR has since merged, check the merged revision first.

### Engineering snapshot · 23 December 2026

| Evidence | What it establishes |
| --- | --- |
| [Demo changes](https://github.com/Kishor2220/drive-sentinel/commit/8d649729b6980e56c0a86a49094ea3403d3a9c8e) | Incident images, sampled replay, zone editing, readiness, short-reach review, paginated PDF and offline pedal trace checks were added. |
| [Overlapping-hand repair](https://github.com/Kishor2220/drive-sentinel/commit/ab6f7444e2f5c202295c0148642ce9c79c7896ba) | A brief second hand in the same zone keeps its own trigger. Reviewing a short gear reach no longer counts a continuous steering reach twice. |
| [Lighting repair](https://github.com/Kishor2220/drive-sentinel/commit/8b37b923b25420b64609bca934d5df1521d4bf7e) · [all four CI jobs passed](https://github.com/Kishor2220/drive-sentinel/actions/runs/51219846900) | The Windows 3.11 and 3.13 jobs each passed the repeated lighting checks. Both PostgreSQL tests skipped on Windows passed separately. The frontend tests and build passed. |
| [Current CI for `09e3d5b`](https://github.com/Kishor2220/drive-sentinel/actions/runs/51222045922) | All four jobs passed. Both Windows Python versions ran 130 tests (128 passed, two PostgreSQL skips), including native MJPEG reconnect and the new integration regressions. Each also passed 52 focused tests in three orders. The dedicated PostgreSQL job passed both tests; frontend passed 20 tests and built successfully. The PR test merge `c30e65d` has no file differences from `09e3d5b`. |
| Physical evidence | No completed two-device rehearsal, physical detection accuracy or live Hall-sensor validation is documented here. Leave these pending until observed. |

**Current work** — A dark first frame used to leave the phone connection untracked. If the phone disconnected and reconnected, a later replay could include images from before the gap. Tracking stream availability before the lighting check fixed the boundary. Dark frames still cannot trigger hand inference.

**Synthetic rehearsal result** — The [two new integration checks](../tests/test_plan_b_integration.py) passed locally, including the restart and checkpoint check. All 52 focused checks passed in three orders. The native MJPEG stream test was skipped locally because OpenCV was unavailable, but passed on both Windows CI jobs for `09e3d5b`. No actual classroom-device trial has been performed. Consult [PR checks for the current revision](https://github.com/Kishor2220/drive-sentinel/pull/1/checks) before using these results.

**Next task** — Use the [teacher walkthrough](DEMONSTRATION_GUIDE.md) on the actual laptop and phone. Capture observations privately with the [physical acceptance tracker](PHYSICAL_ACCEPTANCE.md#machine-readable-completion-tracker). If a physical step fails, record its inputs and visible symptom before changing code.

## Classroom setup

| Input | Placement and purpose |
| --- | --- |
| Camera 1 | Laptop webcam, normally device `0`. Frame the driver's face for identity and liveness checks. |
| Camera 2 | Android phone streaming MJPEG on the same private network. Use a stable wide side angle showing both upper bodies, wrists, steering wheel and gear area. An independent mount works without a rear-view mirror. |
| Instructor pedals | The examiner clicks **Brake** and **Clutch** on the dashboard to simulate presses and releases. No third camera or physical pedal sensor is used in class. |

Get consent from everyone **before starting the server** because camera capture can start before the session. Use a parked mock setup. Keep the phone stream private. Internet access is needed for initial downloads. Rehearse on a private LAN without internet once the required dependencies and models are available.

For a fresh source checkout with Git, Windows PowerShell, the Python launcher with 3.11 or 3.13, and Node.js 22 with npm, run these commands. Stop at any failed step.

```powershell
git clone --branch feature/physical-acceptance-tracker https://github.com/Kishor2220/drive-sentinel.git
Set-Location drive-sentinel
git status --short --branch
git rev-parse HEAD
.\setup.ps1
npm --prefix ui ci
npm --prefix ui run build
```

For an existing checkout, inspect local changes and the branch first. Skip the clone. Build the UI from the same revision as the backend. Follow the [Windows runbook](../FINAL_DEMO_GUIDE.md) for runtime access and recovery.

Set up the two [presentation attack detection models](CAMERA1_SECURITY_HARDENING.md) separately for the full driver check. For instructor attribution, follow the [two-person pose setup](PHYSICAL_ACCEPTANCE.md#optional-two-person-pose-association) before launch. It requires a local model, its SHA-256 and the driver's side in the **raw image**. Never guess the side from the steering wheel or a mirrored preview. Without reliable pose, demonstrate seat-unknown review only.

Start the phone stream. In the same PowerShell window, use the laptop webcam and enter the phone's actual private MJPEG URL, including its port and video path. A phone's landing page is insufficient.

```powershell
$env:DRIVER_CAMERA = '0'
$env:CABIN_CAMERA = Read-Host 'Private phone MJPEG stream URL'
.\start.ps1
```

Open [the local console](http://127.0.0.1:8000) as `examiner`. Read the current password privately from `.runtime/examiner-password.txt` or the configured runtime folder. Stop with Ctrl+C after the demo. Keep runtime files on the examiner's machine.

## Rehearsal

1. **Settings** — confirm both feeds move. Draw the driver face rectangle and cabin zones named `steering` and `gear`. Save them after reconnecting or moving either camera. A visible handbrake can use a custom rectangle. A default rectangle alone cannot establish correct placement.
2. **Candidates and System Health** — enroll and select a consenting candidate. Show both occupants' arms and wrists for several frames. Refresh readiness. Resolve missing models, weak lighting, unclear seats, storage or camera errors before demonstrating those checks.
3. **Live Monitoring** — start a session and complete the randomized blink and head-turn prompts. Show normal steering first. Show four visible hands with the instructor away from controls. Then have the instructor reach into the gear area for several observations and withdraw. Allow five seconds for later samples.
4. Click **Brake**, wait a second and click again to release. Repeat for **Clutch**. Verify the two simulated presses and their releases. End the session.
5. **Evidence & Alerts** — filter by **Cabin zone** and **Review**. Inspect the trigger, move through the samples and compare pedal events with available images. **Reports** — check integrity, download JSON and PDF privately and confirm the final event appears. The PDF summarizes events. Replay images remain in the local store.

## How it works

| Component | Behaviour and where to look |
| --- | --- |
| Examiner console | [React dashboard](../ui/src/main.jsx) talks to [FastAPI](../backend/app.py) through local HTTP actions and WebSocket snapshots. [Camera workers](../backend/cameras.py) receive frames independently. [Readiness](../backend/readiness.py) reports blockers. |
| Driver | [YuNet and SFace](../backend/identity.py) compare the tracked face with the selected enrollment. [Liveness](../backend/liveness.py) checks active responses and [MiniFASNet](../backend/presentation.py) checks possible presentation attacks. [Verification](../backend/verification.py) requires fresh evidence for the same session, candidate and track. |
| Cabin | [MediaPipe landmarks](../backend/landmarks.py) feed [seat estimation](../backend/cabin_pose.py) and [hand tracking](../backend/intervention.py). Compare each hand with the calibrated zones. Three or four visible hands alone never trigger an intervention. |
| Pedals | [Button input](../ui/src/Monitor.jsx) passes through the [pedal adapter](../backend/pedals.py). [Evidence matching](../backend/evidence.py) looks for nearby images from each camera within two seconds either side of an event. Uncalibrated times are approximate. Missing evidence stays explicit. |
| Replay | [Capture](../backend/evidence.py) and [sampling](../backend/replay.py) retain the trigger and available cabin JPEGs up to five seconds either side, at most 25 images. [The inspector](../ui/src/Records.jsx) plays these samples. No continuous MP4 is recorded. Pause, disconnect, heavy activity or early session end can shorten a replay. |
| Records | [SQLite store](../backend/store.py) links event hashes and image digests. Ending a session signs its chain head with Ed25519. [PDF export](../backend/reports.py) paginates the timeline. [Independent checkpoint verification](../CHECKPOINT_VERIFICATION.md) requires separately retained evidence. [PostgreSQL replication](POSTGRES_SYNC.md) is optional. |

### How to interpret a reach

- One observation cannot establish a reach. A two-frame instructor estimate on the same hand in the same zone can produce a brief review if it ends before confirmation. Very fast or hidden motion can still be missed.
- The default sustained threshold is three consecutive observations with gaps up to 500 ms. A stable instructor estimate can give `suspected_intrusion`. A sustained unassigned entry gives `review_required`. A stable driver's ordinary control use alone should stay clear.
- With crossing wrists, occlusion, lost pose, poor light or a stale feed, preserve uncertainty. A 2D overlap cannot prove contact, pressure, ownership or intent. See the [Plan B scenarios and scoring instructions](CAMERA2_MONITORING.md).

### Hardware boundary

The proposed hardware uses a magnet moving relative to a Hall-effect sensor on an instructor pedal. Validate direction, thresholds, noise, release and linked pedal movement on the actual rig before drawing conclusions. [The bench checker](../tools/hall_check.py) accepts an already digitized CSV only. It neither reads live hardware nor identifies who pressed a linked pedal. Hardware validation is separate from the classroom demo.

## Verification

Run from the repository root after setup. The first command uses the seed from the [historical lighting failure](https://github.com/Kishor2220/drive-sentinel/actions/runs/51217022563/job/158197429953). The repeated loop shuffles software cases, so passing it cannot measure real-world accuracy.

```powershell
$python = '.\.venv\Scripts\python.exe'
& $python -m tools.plan_b_loop --rounds 1 --seed 51217022564
& $python -m tools.plan_b_loop --rounds 3
& $python -m unittest discover -s tests -v
npm --prefix ui test
npm --prefix ui run build
```

Start with [lighting](../tests/test_lighting.py), [demo and overlap cases](../tests/test_demo.py), [camera integration](../tests/test_plan_b_integration.py) and [scoring](../tests/test_score_cabin.py). Check the [workflow](../.github/workflows/test.yml) for Windows 3.11 and 3.13, the frontend job and the separate PostgreSQL job. Match the run to the actual commit. Report all skipped cases.

## Finish line

- [x] Verify the lighting regression on both Windows jobs at `8b37b92`.
- [x] Verify a synthetic pause, resume, gear alert, both simulated pedals, signed export and restart.
- [x] Verify all four PR jobs for application revision `09e3d5be623eb3532b4c83d340954a4887d04355` (run `51222045922`).
- [ ] Confirm the exact checkout and its checks on the classroom laptop before rehearsal.
- [ ] Complete the rehearsal on the actual laptop and phone. Check normal driving gestures, short and sustained reaches, occlusion, low light, lost connection and recovery. Record misses, false alerts, ambiguous results and latency by condition.
- [ ] Repeat the restart and replay check with the actual devices. Verify report completeness and integrity after reopening the session.
- [ ] Complete the [stationary acceptance checklist](PHYSICAL_ACCEPTANCE.md) and [evaluation record](../AI_EVALUATION_GUIDE.md) privately. Record device setup and commit. Keep the physical Hall-sensor work explicitly pending until tested.
- [ ] Finalize the teacher presentation using only demonstrated results. Explain remaining limitations and the examiner's role.

Never commit participant images, names, biometric templates, credentials, real stream URLs, private reports, keys or worksheets. See [privacy and consent](PRIVACY_AND_CONSENT.md). A new account needs the repository and these instructions, never a copy of anyone's runtime data.
