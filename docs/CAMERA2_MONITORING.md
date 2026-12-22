# Camera 2 · Plan B

The examiner reviews possible reaches during a stationary mock session.
A camera sees a hand projected over a control. It cannot establish pressure,
physical contact, intent or who drove the car. No state assigns a violation.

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
| Hand enters briefly? | observing while confirmation is pending. A brief reach can be missed. |
| Driver alone holds a control? | clear after stable driver association, limited to what the camera observed. |
| Pose model missing, seat unknown or pose lost? | Sustained unassigned zone entry gives review_required. No instructor attribution. Ordinary steering can require review in this mode. |
| Hands cross or disappear? | Ambiguous matches lose their history. Independent tracks continue. Zero detected hands is uncertain. |
| Camera too dark, stale or disconnected? | Observation unavailable, old confirmation discarded. Inspect lighting and recover fresh observations. |
| Several alerts at once? | Instructor zones take priority, followed by unassigned zones. Within a group, longest streak wins, then zone name. |
| What is saved? | Session events store changes in state, reason, counts and zone labels. The cabin event omits raw wrist trajectories. |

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
