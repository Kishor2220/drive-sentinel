# Camera 1 physical validation procedure

Status: **pending operator execution**. No item below has been marked passed
by software tests.

For each run, start a new session, select the consenting candidate, record
lighting/camera position, and retain no raw test recordings in the repository.

- Confirm genuine candidate recognition; try a different enrolled candidate.
- Remove the face and return it; repeat with partial/second faces and an
  instructor outside the intended driver region.
- Repeat at natural downward/head-turn angles and varying even lighting.
- Complete blink and head-turn challenges in the requested order.
- Try a printed image, phone-displayed image, and prerecorded-phone replay.
- Complete liveness, then replace the observed candidate; verify the old
  completion and full-verification lease are invalidated.
- Disconnect and reconnect Camera 1; end and restart a session.
- Record PAD model/version/checksum, inference latency, process memory, and
  every `unavailable`, `uncertain`, or suspected-spoof result.

Do not interpret a detection as a candidate verdict. Escalate unexpected
acceptance of any presentation attack before operational use.
