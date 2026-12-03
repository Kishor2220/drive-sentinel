# Local AI models

Models are downloaded only by `tools/fetch_models.py` into `%LOCALAPPDATA%\DriveSentinel\models`, never committed. Every manifest item has a trusted HTTPS source, version, license, and SHA-256. YuNet/SFace support local face detection and comparison. MediaPipe Face/Hand task files support optional CPU landmark processing for advisory liveness and cabin-zone monitoring.

AI outputs are advisory. A hand detection does not establish ownership or instructor intervention. Basic blink/head-turn challenges do not provide certified presentation-attack detection.
