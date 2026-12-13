# Known limitations

Physical synchronization is unknown until calibration. Liveness is a basic local webcam challenge, not certified anti-spoofing; blink/head-turn thresholds need real-hardware retesting across lighting, cameras, positioning, glasses, and accessibility needs. Hand zones cannot reliably establish hand ownership or prove instructor intervention. PostgreSQL sync requires a user-provided local DSN and optional driver. The prototype never returns an automated driving-test decision.
# Camera 1 presentation-attack gate (2026-12-10)

Camera 1 now fails closed for unified verification when its local
presentation-attack model is absent, invalid, uncertain, or suspects a spoof.
The open MiniFASNet source was evaluated, but no stable public model artifact
with independently pinned HTTPS checksum was approved for automatic download.
Consequently, full verification is intentionally unavailable until a reviewed,
checksummed local ONNX model is installed. Active liveness alone does not
defeat replay video, masks, injection, or deepfake attacks. See
`CAMERA1_SECURITY_HARDENING.md` and `CAMERA1_PHYSICAL_VALIDATION.md`.


## Audit qualification

See ../THREAT_MODEL.md for local account privileges, checkpoint rollback, LAN camera trust and model limitations. Calibration uncertainty and actual sensor latency require physical measurements. The corrected PAD input invalidates accuracy conclusions drawn from earlier builds. Sustained full-load resource bounds and recovery from whole-volume exhaustion remain unmeasured.

