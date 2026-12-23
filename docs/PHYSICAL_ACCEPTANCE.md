# Stationary physical acceptance

Use a consented test session on a parked mock rig. Record release commit, camera mount, device settings, lighting, sample count and examiner locally. Every row requires an actual observation before sign-off.

| Test | Setup | Procedure | Expected result and acceptance criterion | Actual result |
|---|---|---|---|---|
| Genuine candidate | Consented enrollment, even light | Select candidate, start session, complete both prompts | Identity and fresh PAD/liveness observations refer to the same track. Record failures and timings. | Pending |
| Different candidate | Enroll A and seat B | Observe through a full confirmation interval | No unified verification of A. | Pending |
| Printed photograph | Use consenting candidate material on stationary rig | Present the material during monitoring and a new challenge | No verified result. Record PAD state and examiner observation for every trial. | Pending |
| Phone-displayed photograph | Use consenting candidate material on stationary rig | Present the material during monitoring and a new challenge | No verified result. Record PAD state and examiner observation for every trial. | Pending |
| Prerecorded video | Use consenting candidate material on stationary rig | Present the material during monitoring and a new challenge | No verified result. Record PAD state and examiner observation for every trial. | Pending |
| Random order | Genuine candidate and active session | Try a partial sequence, then complete a new sequence | Only the complete presented sequence qualifies within its deadline. | Pending |
| Substitution | Two consenting adults | Change seats during a challenge and after completion | Previous confirmation clears and fresh evidence is required. | Pending |
| Multiple faces | Two consenting adults | Bring both faces into Camera 1 view | Ambiguity prevents verification. | Pending |
| Lighting | Document lighting and distance | Repeat genuine and presentation trials in each lighting condition | Record errors separately by condition. Unusable frames cannot verify. | Pending |
| Reconnect | Running session | Disconnect each source and reconnect independently | Stale success clears. Fresh observations return after reconnection. | Pending |
| Cabin zones | Record calibrated zone and camera mount | Enter, hold, exit zone and repeat with two hands | Advisory event reflects observed zone. Ownership stays uncertain. | Pending |
| Benign movement | Driver and examiner at rest | Perform normal steering, gear selection and reaching | Record false alerts and examine available timestamps. | Pending |
| Simulated pedals | Two live sources | Press and release brake and clutch including closely spaced presses | Source remains simulated and each accepted edge is recorded once. | Pending |
| Optical calibration | Mount both devices and display cue | Run calibrate.ps1 and repeat transitions | Record measured samples, uncertainty and signed offsets for both sources. | Pending |
| Integrity | Ended disposable session | Open report, verify checkpoint and available evidence | Chain, checkpoint and media checks all succeed. | Pending |
| Report downloads | Same ended disposable session | Download PDF and JSON, compare session, duration and events | IDs, summary counts and integrity agree. Record any missing or clipped details. | Pending |

Before the first trial, sign in and refresh System Health → Pre-test readiness. Record camera IDs, model pins, mount, calibration, commit and consent in private examiner notes. Repeat the full matrix under each declared lighting and placement condition. For every trial record an anonymous trial code, independent truth, actual outcome, elapsed time, sample count and any missing observations. After the session export the manifest, verify a protected copy independently, and compare the dashboard report. Mark incomplete rows pending. See ../AI_EVALUATION_GUIDE.md and ../FINAL_DEMO_GUIDE.md.

## Machine-readable completion tracker

The tracker is an optional standard-library CLI for recording the 16 checklist rows per planned condition. It does not evaluate camera footage, measure accuracy, or certify a release. Use a private directory outside the checkout; never commit trial records, participant information or images. Use anonymous condition labels and observation references. Retain the original release SHA and planned conditions independently before testing.

From the repository root in PowerShell, set the full SHA of the application actually being tested (for a source checkout, `git rev-parse HEAD`; for a packaged release, use its recorded application commit):

```powershell
$release = git rev-parse HEAD
$worksheet = 'D:\ExaminerArchive\physical-acceptance.csv'
python -m tools.physical_acceptance init $worksheet --release $release --condition even-light --condition low-light
```

The parent directory must already exist and be private. Choose labels that match the planned lighting and camera placement conditions. Every row starts pending. Edit only status and observation: use pending, pass or fail; a pass or fail requires a nonempty examiner observation. Continue to use the separate AI evaluation worksheet for trial-level counts, uncertainty and latency.

```powershell
python -m tools.physical_acceptance check $worksheet --release $release --condition even-light --condition low-light
$LASTEXITCODE
```

Use the same full SHA and all originally planned conditions. Exit 0 means every expected row has an examiner-recorded pass, 1 means failed, pending or missing rows remain, and 2 indicates invalid input or an I/O error. Initialization refuses to overwrite an existing worksheet. The JSON summary omits observation text but includes condition labels; keep it private too. A completed checklist is not evidence of biometric accuracy, production suitability or independent approval. The tracker does not prevent deliberate editing of a worksheet.

## Camera 2 expanded hand tracking (development)

The detector is configured for up to four visible hands, not a guarantee that all hands are found. Track IDs are short-lived geometric associations, not biometric identities. A missing observation, ambiguous association, source change or session boundary resets confirmation. Three or four visible hands alone do not trigger a warning. See the [Camera 2 decision table and regression loop](CAMERA2_MONITORING.md). No driver/instructor ownership or actual steering contact is inferred.

Repeat trials with zero, one, two, three and four visible hands, normal driver steering, reaching from both seats, crossing wrists, occluded hands, rapid movement, lighting changes and camera reconnect. Independently label actual visible count, true ownership and zone entry. Record misses, incorrect counts, ID changes and false alerts. Measure frame rate on the actual Windows laptop. Pose-based ownership and physical accuracy are not established.

### Optional two-person pose association

The pose adapter is optional and disabled unless an examiner provisions a local MediaPipe Pose Landmarker task file, records its SHA-256, and explicitly calibrates the driver side of the **raw cabin camera image**. Do not assume left or right from steering-wheel position or a mirrored preview. Obtain the file from an official trusted source, review its license, and keep it outside Git. The examiner-provided checksum detects subsequent changes, not publisher authenticity. No pose artifact has been provisioned or measured in this development environment.

In PowerShell before starting the server:

```powershell
$env:DRIVE_SENTINEL_CABIN_POSE_MODEL = 'C:\PrivateModels\pose_landmarker_lite.task'
$env:DRIVE_SENTINEL_CABIN_POSE_SHA256 = (Get-FileHash -Algorithm SHA256 $env:DRIVE_SENTINEL_CABIN_POSE_MODEL).Hash.ToLower()
# EXAMPLE ONLY: change to the actual calibrated side in the raw image.
$env:DRIVE_SENTINEL_CABIN_DRIVER_SIDE = 'right'
.\start.ps1
```

Require two separated visible shoulder pairs and all four shoulder/elbow/wrist chains, confidence and presence checks, unique near-wrist associations, and consecutive matching track observations. Incomplete or conflicting observations are uncertain; no model or inference failure must disable hand counting. D? and I? mean provisional seat associations, not identity. Possible instructor-seat zone entry is an advisory; normal driver-seat zone observations can suppress generic warnings for that hand only. A third person, hidden arm, crossed wrists or changed camera angle can invalidate these assumptions. Recalibrate after changing the mount. Do not use the estimates for automated driving-test decisions.

Physical trials must measure the rate of correct, incorrect and uncertain seat associations, missed instructor reaches, false alerts during ordinary steering, and the change in frame rate from running both models. The synthetic geometry tests do not run the optional pose model.
