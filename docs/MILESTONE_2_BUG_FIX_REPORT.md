# Milestone 2 stabilization report

## Fixed

- Camera shutdown could leave a monitor waiting on a native `VideoCapture.read` while its worker was not yet available for cleanup. This allowed retry activity to continue during Ctrl+C. `CameraHub.stop()` now sets the shared stop flag first, actively closes tracked workers with bounded joins/terminate/kill fallback, then joins monitor threads. Monitors check the stop flag before creating or retrying workers.
- A Ctrl+C delivered to a spawned OpenCV child could surface as `KeyboardInterrupt` during OpenCV calls. The child now treats it as shutdown, releases capture and closes its pipe without a traceback.
- Some OpenCV Windows builds reject FFmpeg timeout parameters for otherwise valid MJPEG feeds. The opener now falls back from parameterized FFmpeg to plain FFmpeg and CAP_ANY; the process watchdog remains the final bounded-read guard.
- The optical tool drew only on mouse release and assumed the preview started at `(0,0)`. It now renders a drag rectangle continuously, preserves selections, maps selection through letterboxing, and provides clear/confirmed centre-selection controls.
- Optical results can be written as JSON with attempted, successful and missed trials plus min/median/P95/max. The values are explicitly command-to-backend-receipt timings, not sensor timestamps or synchronization proof.

## Modified files

- `backend/cameras.py`
- `tools/measure_camera_latency.py`
- `tests/test_camera_worker.py`
- `tests/test_latency_math.py`

Hardware validation remains required before Milestone 2 can be called complete.
