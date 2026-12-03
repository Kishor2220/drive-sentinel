# Milestone 2 architecture

```text
Windows webcam           OpenCV capture worker ┐
Android USB/MJPEG        OpenCV capture worker ├─> Latest frames ─> Local React dashboard
                                              └─> Timestamped evidence for pedal events
                                                          │
Examiner → session/pedal API → host monotonic clock → SQLite ledger and evidence
                                     │                    │
                                     └─ WebSocket ────────┴─ Reports and signed checkpoint
```

## Clock and measured quantities

- **Receipt time** records when OpenCV returns a frame to the laptop. Host monotonic time aligns this with the pedal event clock. UTC is display and report metadata; it does not govern ordering or active-session duration.
- **Capture time** means the camera sensor's exposure time, not the time OpenCV returned. Standard USB webcam and MJPEG paths do not supply a sensor clock that this application can map to the laptop. The capture timestamp and uncertainty stay unknown where there is no real calibration. Receipt-only evidence is labeled approximate.
- **OpenCV read duration** is how long the read call took. Buffering may occur before the call, so it is not camera streaming latency.
- **Receipt-to-browser decode** measures the time from OpenCV receipt until the browser decodes that JPEG on the same laptop. It includes backend and dashboard handling but does not include sensor, USB, or Wi-Fi delay before receipt. It does not claim the moment the display panel lights up.

## Failures and evidence

A camera source does not control sessions. On disconnection the dashboard removes the stale live image, and it shows the view again only when a fresh frame arrives. Existing evidence remains a record from the original event, not the current feed. Pedal events are still simulated, not detections. Approximate receipt alignment can help an examiner find nearby footage but cannot determine what happened at the precise event time. Reports do not make driving-test decisions.

The matcher keeps at most 100 recent frames per camera in volatile memory during an active segment. It picks no more than one JPEG per camera for each manual pedal press/release using a 500 ms candidate window. An uncalibrated receipt match is approximate. A calibrated estimate is marked matched only when its entire stated uncertainty interval is within the window; that allowance is empirical, not a guarantee. It never combines data across sessions or paused segments. The matcher waits briefly for late receipts, then records an audit event. Pausing or ending seals pending work using the frames received so far. The SHA-256 digest of each saved JPEG is committed to the signed event chain; changing or removing it fails the report's integrity check.

Only selected evidence JPEGs are kept. Store the runtime data privately and retain it only as long as your rehearsal needs it. Live camera URLs are local; configure phone sources in the server process, not the browser. No public access is needed.

## Optional hardware calibration

Two different measurements are useful. The dashboard reports receipt-to-decode. The separate optical test reports stimulus command to first corresponding receipt. Neither substitutes for reading a sensor clock. Per-camera optional measured latency and empirical uncertainty permit a **calibrated estimate** on the local clock rather than a source-provided sensor timestamp. Behavior can change with connection, buffering, resolution, lighting, and frame rate. See the [Windows optical procedure](WINDOWS_M2.md#measure-latency-without-buying-equipment) for how to measure without treating an estimate as physical synchronization accuracy.
