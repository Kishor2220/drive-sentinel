# Known limitations

Physical synchronization is unknown until calibration. Liveness is a basic local webcam challenge, not certified anti-spoofing; blink/head-turn thresholds need real-hardware retesting across lighting, cameras, positioning, glasses, and accessibility needs. Hand zones cannot reliably establish hand ownership or prove instructor intervention. PostgreSQL sync requires a user-provided local DSN and optional driver. The prototype never returns an automated driving-test decision.
# Camera 1 presentation-attack gate (2026-12-10)

Camera 1 now fails closed for unified verification when its local
presentation-attack model is absent, invalid, uncertain, or suspects a spoof.
The two reviewed MiniFASNet ONNX files are provisioned in the external model cache on the development laptop. A fresh installation must supply both artifacts matching the release pins. See CAMERA1_SECURITY_HARDENING.md for their origin and locally calculated hashes. Active liveness alone does not
defeat replay video, masks, injection, or deepfake attacks. See
`CAMERA1_SECURITY_HARDENING.md` and `CAMERA1_PHYSICAL_VALIDATION.md`.


## Audit qualification

See ../THREAT_MODEL.md for local account privileges, checkpoint rollback, LAN camera trust and model limitations. Calibration uncertainty and actual sensor latency require physical measurements. The corrected PAD input invalidates accuracy conclusions drawn from earlier builds. Synthetic soak measurements and bounded SQLite capacity tests are recorded in ../RELIABILITY_REPORT.md. Live full-camera workload and whole-volume exhaustion remain unmeasured.

