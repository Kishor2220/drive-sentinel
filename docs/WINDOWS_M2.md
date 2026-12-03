# Milestone 2: Windows camera setup

Use your Windows laptop, built-in webcam, and Android phone. Keep the setup stationary and obtain consent from anyone in view. Do not run this while driving.

## 1. Install from the correct folder

Extract the ZIP. Open its inner `drive-sentinel` folder in VS Code, then use **Terminal → New Terminal** (PowerShell).

```powershell
Test-Path .\requirements.txt
py --list
```

The first command must print `True`. If it prints `False`, run `Get-ChildItem`. If you see `drive-sentinel`, enter it with `Set-Location .\drive-sentinel`. Then run the check again. Do not create a virtual environment in the outer ZIP folder.

```powershell
py -3.13 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

Run these once. Use 64-bit Python 3.13 if it is listed; if you only have Python 3.12, replace `-3.13` with `-3.12`. You do not need to activate the environment or change PowerShell's execution policy. Use the same PowerShell tab for the camera settings and launch command below. The initial dependency download needs internet; the camera session does not need internet access.

## 2. Choose one Android connection

### Option A: USB webcam (preferred)

Plug the phone into the laptop using an existing **USB data cable**. On a phone that supports this feature, tap the USB notification and choose **Webcam** in USB preferences. Not every Android handset or cable exposes the option. [Android USB webcam documentation](https://source.android.com/docs/core/camera/webcam)

Verify that Windows sees the phone as an additional camera (for example, by switching cameras in Windows Camera). Close Windows Camera, Teams, OBS, and other apps that may hold either device. Then set:

```powershell
$env:DRIVER_CAMERA = '0'
$env:CABIN_CAMERA = '1'
```

These are OpenCV device indices, not immutable hardware IDs. If the views are reversed, stop the server, swap the values, and restart. If index `1` doesn't work, try the phone's actual index, such as `2`; never intentionally point both views at the same device.

### Option B: Private Wi-Fi MJPEG

Use this only on a **trusted private network containing your own devices**, for example a private phone hotspot if it permits the laptop to reach the phone directly. The HTTP stream is **unencrypted**; anyone with access to it could view it. Prefer USB if you can't satisfy this condition. Do not use campus/guest Wi-Fi, port forwarding, a public URL, or an Internet tunnel.

1. Install [Android IP Camera from F-Droid](https://f-droid.org/en/packages/com.github.digitallyrefined.androidipcamera/). Allow camera access, deny microphone access, turn off automatic recording, and leave remote access and other streaming services off.
2. Start streaming and use its local IP and MJPEG endpoint. For this prototype's HTTP connector, choose local HTTP mode by disabling TLS, and turn off authentication **if it is enabled** only while on your private isolated network. Stop the phone stream immediately after the demo and restore the settings. Check the [app's MJPEG and server documentation](https://github.com/DigitallyRefined/android-ip-camera#server-url-paths--remote-control-api). If these settings aren't suitable, use USB instead.
3. On the laptop, open the direct MJPEG URL (not just the mobile app control page) to confirm an image arrives. Close that tab before starting Drive Sentinel. Use the phone's actual private IPv4 address and port in PowerShell, without usernames or passwords:

```powershell
$env:DRIVER_CAMERA = '0'
$env:CABIN_CAMERA = 'http://192.168.43.1:4444/video/mjpeg'
```

Replace the example IP. Configuration accepts a private numeric IPv4 address with a direct HTTP stream path. It does not accept hostnames, HTTPS, RTSP, or embedded credentials. Reduce resolution and frame rate in the phone app if the stream falls behind. If the phone gets a different IP after reconnecting, update the variable and restart the backend.

## 3. Start and check the demo

```powershell
.\.venv\Scripts\python.exe -m uvicorn backend.app:app --host 127.0.0.1 --port 8000
```

1. Open [the local dashboard](http://127.0.0.1:8000) on the **laptop**. Keep the server on `127.0.0.1`; the phone serves video to the laptop and does not need access to the dashboard.
2. Confirm that both live feeds appear. Cover one lens briefly, then the other to identify them.
3. Start a session and toggle **Brake** or **Clutch**. Inspect its timeline row for driver and cabin evidence. An unavailable source should not produce substitute evidence.
4. While the session is still running, unplug the phone or stop its stream. The cabin status should show the loss; the driver camera and session controls should keep working. Reconnect the same source and wait for a fresh frame. Make a second pedal event.
5. Pause, resume, end the session, then reopen its report after refreshing the browser. Check its integrity and verify that any saved evidence is still present.
6. Stop the laptop server with **Ctrl+C**. Stop the phone's webcam/stream as well.

Allow several seconds for automatic retries. A changed IP or device index requires restarting with the updated setting. If a camera won't connect, check **Windows Settings → Privacy & security → Camera** and allow desktop apps to use it. Close other camera apps, check the camera index or direct MJPEG URL, and make sure USB Webcam mode or the phone stream is still on. `$env:CABIN_CAMERA = 'off'` runs without Android; the laptop's default source is `0` and either camera can be set to `off`. Don't interpret a missing or receipt-only frame as proof of what a person did.

## Saved sessions and privacy

The app saves selected pedal evidence, not a continuous recording, with the local session data. Live feeds are visible even before you start a session. Do not use real applicant details or capture bystanders. For a fresh, separately removable test run, set a different data folder before launching:

```powershell
$env:DRIVE_SENTINEL_DATA = Join-Path $env:LOCALAPPDATA 'DriveSentinel\M2-Rehearsal'
```

If you want to use a Milestone 1 database, shut down Milestone 1 and back up its **entire runtime directory** before testing Milestone 2 against a copy. Keep the database and signing key together. Never run both versions against the same directory at the same time.

## Measure latency without buying equipment

The dashboard's **receipt-to-browser decode** measurement starts after OpenCV already has the image. Don't use it as a phone-to-laptop or optical measurement.

For an optional hardware check, stop Drive Sentinel first so the camera isn't already in use. Leave the selected camera settings in PowerShell. Point the tested camera at the laptop screen (an existing mirror may let the built-in webcam see its own screen). Run the optical tool for one source at a time:

```powershell
.\.venv\Scripts\python.exe -m tools.measure_camera_latency cabin
.\.venv\Scripts\python.exe -m tools.measure_camera_latency driver
```

Use an empty scene with no participants. Aim the camera at the solid panel on the left. In the live preview on the right, drag a box entirely inside that panel and click **Start optical test**. Keep the framing still. The tool runs 20 cue changes by default (add `--trials 5` for a quick check), measures screen-change command to the first corresponding frame receipt, and records missed trials. Keep the median, p95, worst delay, count of missed trials, connection type, and camera settings. If cues are missed or the test times out, fix framing or connectivity before interpreting it. This includes the laptop screen and measurement software as well as camera and transport delays. It is not a raw sensor timestamp, a certified synchronization result, or an automatic update to calibration.

### Optional calibration for capture-time estimates

Leave calibration unset unless you've timed both your source and its path on the actual setup. A practical independent check uses the **timestamp printed visibly in a captured JPEG**, not the timestamp displayed beside the camera preview:

1. Make a local, high-contrast clock visible on the same laptop screen (an existing mirror can reflect it to the laptop webcam). Save the following as `clock.html`, open it locally in a browser, and keep that window visible in the foreground. The big number is laptop Unix epoch milliseconds. Use a scene without participants.

   ```html
   <!doctype html>
   <meta charset="utf-8">
   <p id="clock" style="font: bold 12vw monospace; margin: 8vh 2vw; white-space:nowrap"></p>
   <script>
   const clock = document.querySelector('#clock');
   function update() {
     clock.textContent = String(Date.now());
     requestAnimationFrame(update);
   }
   update();
   </script>
   ```

2. With Drive Sentinel running, fetch a frame with its receipt header from a second PowerShell window. For the laptop camera use `driver` instead of `cabin`. Open the JPEG and read the printed numbers (reverse the reflection if needed).

   ```powershell
   curl.exe --fail --silent --show-error -D "$env:TEMP\ds-camera-headers.txt" -o "$env:TEMP\ds-camera-frame.jpg" http://127.0.0.1:8000/api/cameras/cabin/frame
   Get-Content "$env:TEMP\ds-camera-headers.txt" | Select-String 'X-Receipt-Unix-Ms|X-Frame-Seq'
   Start-Process "$env:TEMP\ds-camera-frame.jpg"
   ```

3. For each camera, collect at least 20 distinct frame sequences while both feeds run. Compute `header receipt milliseconds − clock milliseconds printed in the JPEG` for each sample. Discard unreadable or duplicated frames; restart the trial if the system clock jumps. Repeat under the network load and lighting you expect for the demo. This estimates visual clock to OpenCV receipt; the screen update and camera exposure add uncertainty.
4. If you can justify the estimate, use a representative delay (for example, the rounded median) and an empirical uncertainty allowance covering observed variation and the display/measurement error. Don't call this allowance a guaranteed bound. If the screen cannot be read, the delays vary too much or the display contribution is unknown, **leave calibration unset**. Keep measurements for each camera and recalibrate after changing camera, resolution, FPS, connection, or buffering.
5. Stop the backend and set only independently measured values before restarting. For example, for a measured cabin delay and an empirically justified uncertainty use the following. Replace the placeholder strings with your own whole-number milliseconds; they are not defaults:

   ```powershell
   $env:CABIN_LATENCY_MS = 'YOUR_MEASURED_DELAY'
   $env:CABIN_UNCERTAINTY_MS = 'YOUR_EMPIRICAL_UNCERTAINTY'
   # Laptop counterpart: DRIVER_LATENCY_MS and DRIVER_UNCERTAINTY_MS
   ```

   To clear cabin calibration, run `Remove-Item Env:CABIN_LATENCY_MS,Env:CABIN_UNCERTAINTY_MS -ErrorAction SilentlyContinue` and restart. Delete the calibration snapshots from your temp folder when no longer needed.
