# Hardware validation checklist

- [x] Local CPU model-load smoke test: YuNet, SFace, MediaPipe Face Landmarker, and Hand Landmarker loaded from the verified cache; no camera data used.

- [ ] With consent, enroll/authenticate a real participant using YuNet/SFace.
- [ ] Measure webcam and phone camera latency/uncertainty using the optical procedure.
- [ ] Validate real blink/head-turn challenge responses; document false accepts/rejects.
- [ ] Validate cabin steering-zone alerts with normal and deliberate reaching motions.
- [ ] Confirm camera reconnect, graceful shutdown, and no stale evidence on the target Windows device.

All AI alerts remain advisory; do not conduct tests in a moving vehicle.
