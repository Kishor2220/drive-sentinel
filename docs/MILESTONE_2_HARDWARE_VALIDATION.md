# Required physical validation

Run these with the real laptop webcam and consenting stationary test setup. Do not perform them while driving.

1. Set `DRIVER_CAMERA=0` and the phone's current private-LAN MJPEG URL as `CABIN_CAMERA`; confirm two distinct live feeds.
2. Start the server, stop the phone stream for 10 seconds, restore it, and confirm only the cabin feed reconnects.
3. Press Ctrl+C while both feeds are active. Confirm the process exits, port 8000 is free, and a second launch succeeds immediately.
4. Run `python -m tools.measure_camera_latency cabin --output cabin-latency.json`; select the actual coloured panel in the live image and retain the JSON result.
5. Start a session, generate simulated brake and clutch events, end it, and inspect each event for explicitly linked or explicitly missing evidence.

Record the date, sources, resolution/FPS configured by the phone, result JSON, reconnect result, and shutdown result. Do not infer physical synchronization accuracy from receipt times alone.
