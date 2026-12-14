# Examiner runbook for Windows PowerShell

From the extracted drive-sentinel directory, run the following commands. A restored installation with its external verified model cache needs only start.ps1. The initial setup requires connectivity for dependencies and missing manifest models. The two PAD ONNX files are separately provisioned as documented in docs/CAMERA1_SECURITY_HARDENING.md.

```powershell
.\setup.ps1
.\start.ps1
```

Open http://127.0.0.1:8000, sign in as examiner, and use the password in the private runtime directory. It rotates at launch and after eight hours on the next request. Active WebSocket access expires at the deadline. Close the browser and restart the console to rotate immediately. Repeated invalid credentials temporarily rate-limit HTTP login attempts.

The launcher creates an account-private runtime directory on Windows and checks ACLs on existing runtime files. If it rejects a shared directory, stop and use an examiner-controlled private runtime. Avoid synced folders and shared backups. New Windows signing keys and new enrollment vectors use current-user DPAPI. Earlier PEM keys and enrollment vectors remain readable in their prior format. Use private ACLs for legacy data. Candidate deletion removes the live enrollment rows. SQLite secure-delete applies to deleted cells. Prior backups and outstanding WAL snapshots have independent retention.

1. Use a stationary rig and collect consent. Open System Health and run the readiness check. Address each required item. Record optical calibration separately.
2. Select the enrolled candidate, then start a session in Live Monitoring. Observe the separate identity, PAD and liveness states. Exercise both randomized steps. Record examiner observations in the physical checklist.
3. Check both cameras and simulated brake/clutch controls. Pause the session before changing camera sources. Review the evidence timeline, end the session and download JSON and PDF.
4. Export and independently retain the signed manifest using CHECKPOINT_VERIFICATION.md. Review each row of docs/PHYSICAL_ACCEPTANCE.md and enter anonymous trial outcomes using AI_EVALUATION_GUIDE.md.
5. For strict offline testing use an isolated private camera LAN without an Internet route, or disconnected USB cameras. The native MediaPipe library emitted a failed Clearcut upload diagnostic in a synthetic soak. The log did not establish the contents or success of any transfer.

## Recovery and backup drill

Stop the service cleanly with Ctrl+C. Keep a consistent stopped copy of the entire runtime, including the signing key and any SQLite sidecars. Restrict backup ACLs and use an examiner-controlled encrypted backup destination. Preserve access to the original Windows DPAPI profile for protected records. Retain manifest and fingerprint separately. A copy of a live SQLite main file alone can omit committed WAL data.

Restore the backup to a fresh private directory under the same Windows profile. Substitute actual examiner-selected paths below. Verify before restarting. Keep the original and suspect copies untouched.

```powershell
$env:DRIVE_SENTINEL_DATA = 'D:\ExaminerPrivate\restored-runtime'
.\.venv\Scripts\python.exe -m tools.checkpoints verify $env:DRIVE_SENTINEL_DATA D:\ExaminerArchive\exam-001.json --fingerprint YOUR_RECORDED_PUBLIC_KEY_SHA256
.\start.ps1
```

A recovered active session pauses at its last durable event. Unresolved image requests receive explicit missing links. Storage failures during finalization leave the session open for a retry. Restore free space or the matching backup before resuming. Verification of an old anchor covers only the sessions listed in it.

## Re-run software verification

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
npm --prefix ui test
npm --prefix ui run build
.\.venv\Scripts\python.exe tests\browser_audit.py
.\.venv\Scripts\python.exe -m tools.soak --seconds 300
.\package.ps1 -Destination D:\ExaminerArchive\Drive-Sentinel-release.zip
```

## V2 examiner walkthrough

Open Overview after native sign-in. Select System Health and use **Check again** to inspect required items. Open Candidates to enroll with explicit consent using an image or the existing driver frame. Select the candidate there or in the Live Monitoring control deck. Confirm the selected name before starting the examination.

Use the clock and session actions above the two feeds. Expand frame timing for receipt and uncertainty, and use the fullscreen controls for a larger view. Read cosine similarity, PAD, challenge progress and the verification lease separately. Camera 2 reports a zone observation and uncertain ownership. End the session only when ready to finalize it.

Select a record in Test Sessions to investigate its events or open its report. Evidence & Alerts provides categories, observation status and an image inspector. Reports provides downloads, the local signing-key fingerprint and the offline export command. Compare the fingerprint with an independently retained value. Settings supports camera preview and normalized rectangle editing. Pause or end the session before saving new sources or zones.

If examiner access expires, select **Sign in again** and use the current runtime credential. Keep the credential file and screenshots of real sessions private. The before/after QA collection contains only disposable fixture data.
