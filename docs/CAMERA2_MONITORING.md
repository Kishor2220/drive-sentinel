# Camera 2 · Plan B

The examiner reviews possible reaches during a stationary mock session.
A camera sees a hand projected over a control. It cannot establish pressure,
physical contact, intent or who drove the car. No state assigns a violation.

## Classroom rehearsal

Use two cameras and the examiner's **Brake** and **Clutch** buttons. There is no
third camera. Use a stationary, consented mock setup. Keep images, reports,
credentials and optional sensor traces private.

1. Run the [software checks](#how-the-loop-runs) and start the updated build
   with `.\start.ps1`. Open the [local console](http://127.0.0.1:8000).
2. In **Settings**, frame the driver's face and use an independent side mount
   that shows both occupants' arms, steering and gear. No mirror is required.
   Select each rectangle, drag it on the live image and **Save zones**.
   Confirm the [pose model and raw image side](PHYSICAL_ACCEPTANCE.md#optional-two-person-pose-association)
   before demonstrating seat attribution. In **System Health**, refresh after
   both occupants show their wrists. Without reliable pose, show only seat-unknown review.
3. In **Live Monitoring**, start a session. Show ordinary steering first.
   Have the instructor reach into the gear rectangle for several observations,
   withdraw and wait five seconds. Click each simulated pedal once to press,
   wait a second and click again to release. End the session.
4. Open **Evidence & Alerts**, select **Cabin zone** and **Review**, select the
   reach and play the samples. Check the trigger and surrounding images.
   In **Reports**, verify the completed session and download the PDF.
   Compare the zone, pedal names, simulation labels and final event.
   If images are missing or integrity fails, stop and investigate.

The replay stores original JPEG samples up to five seconds either side of the
trigger. The slider uses receipt offsets, not measured capture times. Sampling
is bounded to 25 images per incident. After eight concurrent pending replays,
new incidents keep pre-trigger and trigger images only. Pause, disconnection
and session end cut the clip short. A missing image never implies a clear view.
Older records have no retroactive replay.

### Optional bench check

Outside the classroom, record a private **digital** CSV with header
`ms,brake,clutch`, increasing integer milliseconds (at most 40 ms apart)
and binary levels. Start released, press and release the brake, then the clutch.
Hold each state for at least 80 ms. Use the measured active level, 0 or 1.

```powershell
python -m tools.hall_check D:\Private\bench.csv --active-level 1
```

This checks the recorded sequence through the pedal adapter. It does not
read a sensor, set an analog threshold, prove who moved a linked pedal or
write live session events. The physical sensor and live interface remain untested.

## How the loop runs

Every update to the pull request runs the Python suite on Windows 3.11 and
3.13, the dashboard tests and build, and the separate PostgreSQL integration
job. The focused loop runs the Camera 2 cases in seeded orders. It stops on a
failure, error, skipped case or empty run and prints the reproduction command.
A different seed changes test order. It does not create new physical scenes.

From a checkout with the project dependencies installed, run these commands
in PowerShell to repeat the focused checks and run the wider software checks.

```powershell
python -m tools.plan_b_loop --rounds 3 --seed 1
python -m unittest discover -s tests -v
npm --prefix ui ci
npm --prefix ui test
npm --prefix ui run build
```

For each new failure, retain the failing seed or a minimal synthetic fixture,
add a regression assertion, fix the cause, repeat the failing case and run the
full suite. Investigate intermittent failures even if a later run succeeds.
Keep raw images, participant details and private worksheets outside Git.

## How a reach is reported

Calibrate the driver side in the raw image. Configure named rectangles for the
actual controls in view. Only steering has a default. The optional pose model
uses both occupants' shoulders, elbows and wrists to estimate a seat for each
detected hand. The estimate requires a unique wrist match. Each hand has its
own consecutive count for each zone. Any of its 21 landmarks can enter a zone.
The default requires three consecutive observations with gaps at most 500 ms.
The thresholds are engineering defaults awaiting physical evaluation.

| Examiner question | Expected result |
| --- | --- |
| All four hands visible, instructor away from controls? | Count alone never alerts. The legacy extra_hands field only means more than two visible. |
| Only two hands visible, one from each seat on a control? | A stable instructor-seat reach can trigger suspected_intrusion even with one detected hand. Partial pose visibility can prevent the seat estimate. |
| Driver holds the wheel while instructor reaches for gear? | Gear is the primary alert. The report lists every sustained instructor zone separately from unassigned zones. |
| Hand enters briefly? | Two consecutive instructor estimates on one tracked hand in a zone produce a brief review if the reach ends before confirmation. A single frame can still be missed. |
| Driver alone holds a control? | clear after stable driver association, limited to what the camera observed. |
| Pose model missing, seat unknown or pose lost? | Sustained unassigned zone entry gives review_required. No instructor attribution. Ordinary steering can require review in this mode. |
| Hands cross or disappear? | Ambiguous matches lose their history. Independent tracks continue. Zero detected hands is uncertain. |
| Camera too dark, stale or disconnected? | Observation unavailable, old confirmation discarded. Inspect lighting and recover fresh observations. |
| Several alerts at once? | Instructor zones take priority, followed by unassigned zones. Within a group, longest streak wins, then zone name. |
| What is saved? | Session events store changes in state, reason, counts and zone labels. Review incidents also keep sampled images locally. The event omits raw wrist trajectories. |

## Evidence still needed

The automated matrix covers 2 seating arrangements × 64 ordered nonempty
subsets of four synthetic wrists × 16 control-zone combinations. It tests
decision logic given landmark inputs. Separate tests inject mock model outputs
through the camera callback, dashboard API and audit store.

Use the [stationary checklist](PHYSICAL_ACCEPTANCE.md) with consent for every
planned mount and lighting condition. Compare ordinary steering, gear changes,
hands resting, reaching from either seat, occlusion, glare, low light, recovery
and reconnect. Log misses, false alerts, unknowns, wrong zones and time to alert
against independent observations. Keep unknowns in the denominator. Repeat on
the target laptop and measure both camera frame rates. Use the
[model comparison](CABIN_MODEL_BENCHMARK.md) for per-seat counts separately.
The checklist stays open until actual trial records exist.

## Measure reach alerts from a completed session

Use a parked mock setup with consenting participants. Before testing, name
the zones and decide the trial windows independently of the detector output.
Include normal steering, a normal gear change, hands resting, a brief reach,
a sustained reach, crossed wrists and recovery under each lighting condition.
Leave a neutral interval between trials. Use the session elapsed clock, which
stops during pause. Avoid trial windows across pauses.

1. End the session and download the JSON report. Keep it private.
2. Prepare an independent CSV in the same private directory. Replace the sample
   ID in each row with the report's session.id. Enter anonymous trial codes
   and condition names. Write the exact configured zone for each instructor
   reach and leave the zone blank for normal activity. Use one target per row.
3. Run the scorer locally from the repository root. Save the output privately.

Example labels for a fictional session follow.

```csv
session_id,trial,condition,start_ms,end_ms,truth,zone
example,N1,day,1000,4000,normal,
example,R1,day,5000,7200,reach,steering
example,R2,dim,9000,11200,reach,gear
```

```powershell
python -m tools.score_cabin "D:\ExaminerArchive\report.json" "D:\ExaminerArchive\labels.csv"
```

The scorer reads a trusted completed export. It checks the report's recorded
integrity fields and timeline structure. It cannot authenticate an edited JSON
file. Use the [independent checkpoint procedure](../CHECKPOINT_VERIFICATION.md)
for verification of the underlying ledger.

| Metric | Interpretation |
| --- | --- |
| correct_zone_recall | Fraction of labelled reaches with a new instructor alert for the expected zone. Unknowns, outages and misses remain in the denominator. |
| normal_windows_with_new_alert | Fraction of labelled normal windows with any new instructor alert. Check the silent window count alongside this rate. |
| median_matched_delay_ms | Median time from the labelled reach start to the first correct logged alert, only for matched reaches. This includes processing and excludes screen rendering. |
| reach_windows_with_wrong_zone | Windows with an unexpected zone, even if the expected zone also triggered. |
| zone_onsets_outside_windows | New zone alerts outside annotations. Review these separately. |

Windows include their start and exclude their end. One held alert cannot earn
credit again when only the hand count changes or another trial begins.
The original windows_with_review and windows_with_uncertainty_or_outage metrics
count events inside windows. The windows_overlapping_review and
windows_overlapping_uncertainty_or_outage metrics also include states that
began earlier and continued into the window. Per-trial review and uncertain
flag overlaps, while review_event and uncertain_event flag in-window events. Recovery exactly at the start excludes the prior state.
Pause and resume clear prior flags without adding a camera event. These flags
describe the last recorded state and cannot establish continuous coverage.
An unassigned hand is a review observation. It never counts as an instructor
alert. The ledger logs transitions, so a quiet window can reflect a steady
state or a gap. Silence cannot prove the camera worked. A null rate means the
denominator was zero. Treat the intervals as descriptive for repeated trials
on the same people. This output never changes a candidate decision or marks a
physical checklist row as passed.
