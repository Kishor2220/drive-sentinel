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
