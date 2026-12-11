# Camera 2 cabin monitoring

Camera 2 is a local, advisory MediaPipe Hand Landmarker input. It evaluates hand landmarks against normalized, named rectangles configured for the cabin image. The initial `steering` region is conservative and must be calibrated for the physical camera placement before it is relied on in a demonstration.

An observation becomes `suspected_intrusion` only after consecutive matching frames. Each state/zone change is added once to the active session’s signed audit timeline; individual frames and landmark trajectories are not persisted by this feature. The result has intentionally uncertain ownership: it is an alert for examiner review, never evidence of a candidate action or an automated decision.

Future camera-specific regions such as gear and pedal areas must be set from a measured calibration procedure rather than assumed from this default.
