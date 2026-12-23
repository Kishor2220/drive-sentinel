# Drive Sentinel classroom demonstration

**What to show** — A normal steering movement, a possible instructor reach, a simulated brake and clutch press, and the evidence an examiner can review.

## Before class

Use a stationary mock setup with consenting participants. Get consent before launching the server. Use an anonymous demo candidate and keep the screen clear of real names, credentials and previous reports.

1. Follow [setup from source](PROJECT_HANDOFF.md#classroom-setup) on the Plan B branch. Keep the same checkout for the dashboard and backend.
2. Point the laptop webcam at the driver. Place the phone to one side so both sets of arms, steering and gear stay visible. The phone and laptop must be able to communicate on the same private network.
3. Connect the phone's HTTP MJPEG stream. Use **Settings** to adjust the face, `steering` and `gear` rectangles. Save the zones. Select the enrolled candidate and use **System Health → Check again**.
4. Resolve any blockers for the features you plan to show. Seat attribution needs a working pose model and the correct driver side in the raw phone image. Identity, the blink and head-turn challenge, and presentation attack detection each have their own status.

### Software rehearsal without devices

Run this in PowerShell from the repository root after setup.

```powershell
.\.venv\Scripts\python.exe -m unittest -v tests.test_plan_b_integration.CabinSessionTests.test_classroom_evidence_survives_restart
```

Expect one passing test. It uses synthetic images, simulated hand positions and a temporary database. It starts a session, pauses and resumes, triggers a gear review, exercises the pedals and reopens the session in a new app instance. It checks the trigger image, eight pedal evidence links, the downloaded JSON and PDF, and the signed checkpoint. This is an API test. It cannot assess the physical view, real model accuracy or browser controls.

## Two-minute live walkthrough

| Time | Show | Say |
| --- | --- | --- |
| 0–20 s | Open **Live Monitoring** and show both feeds. | “The laptop watches the candidate. The phone shows both people and the controls. The examiner makes the final decision.” |
| 20–40 s | Start a session. Follow the liveness prompts if available. | “We compare the driver with the enrolled candidate. We also check for a live response. If a check is unavailable, we show that.” |
| 40–60 s | Keep all four hands visible. The driver steers normally while the instructor keeps their hands away. | “Four hands are normal for two people. We look at which hand enters a control area.” |
| 60–80 s | Have the instructor reach into the gear rectangle, hold briefly, withdraw and wait five seconds. | “The system flags a possible reach for review. A camera view alone cannot prove contact.” |
| 80–95 s | Click **Brake**, wait one second, release. Repeat with **Clutch**. End the session. | “These buttons simulate instructor pedals. The proposed hardware would use a magnet and Hall-effect sensor. No sensor is connected for this demo.” |
| 95–120 s | Open **Evidence & Alerts**, filter **Cabin zone → Review**, and select the incident. Show the trigger, replay and **Reports** PDF. | “We store available images around the event. Here are the recorded times and the integrity result. The examiner reviews the evidence.” |

**Kannada summary**

> ಲ್ಯಾಪ್‌ಟಾಪ್ ಕ್ಯಾಮೆರಾ ಚಾಲಕರ ಮುಖವನ್ನು ಗಮನಿಸುತ್ತದೆ. ಫೋನ್ ಕ್ಯಾಮೆರಾ ಇಬ್ಬರ ಕೈಗಳ ಚಲನೆಯನ್ನು ಗಮನಿಸುತ್ತದೆ. ನಾಲ್ಕು ಕೈಗಳು ಕಾಣಿಸಿದ ಮಾತ್ರಕ್ಕೆ ಅದು ತಪ್ಪಲ್ಲ. ಗೇರ್ ಅಥವಾ ಸ್ಟೀರಿಂಗ್ ಹತ್ತಿರ ಕೈ ಬಂದಾಗ ಪರಿಶೀಲನೆಗಾಗಿ ಚಿತ್ರಗಳನ್ನು ಉಳಿಸುತ್ತೇವೆ. ಈ ಡೆಮೊದಲ್ಲಿ ಪೆಡಲ್‌ಗಳಿಗೆ ಬಟನ್‌ಗಳನ್ನು ಬಳಸುತ್ತೇವೆ. ಅಂತಿಮ ನಿರ್ಧಾರ ಪರೀಕ್ಷಕರದ್ದು.

## If something goes wrong

| Symptom | Response |
| --- | --- |
| Phone feed is blank | Pause. Verify the phone stream is running and its private video URL opens on the laptop. Reconnect, recheck framing, save zones and resume. |
| Dark image or glare | Improve lighting and wait for fresh frames. Repeat the action only after the view is usable. |
| Seat unknown | Check the raw image side, pose configuration and both sets of wrists. Describe the observation as unassigned if it remains unclear. |
| No saved reach | Check the selected session, review filter, control rectangles and hand visibility. Report a miss if the event was absent. Never present a button press as a hand detection. |
| Short replay or missing pedal image | A gap, pause or early stop can limit available samples. Replay uses still images, up to five seconds either side. Pedal images are matched separately. |
| Integrity failed | Stop using that record as evidence. Preserve it privately and follow [checkpoint verification](../CHECKPOINT_VERIFICATION.md). |

After the rehearsal, close the server cleanly, restart with `.\start.ps1`, sign in again and open the same completed session. Compare the trigger, both simulated pedal events and report with the original. Record actual results in the [private checklist](PHYSICAL_ACCEPTANCE.md). Stop the server after use.
