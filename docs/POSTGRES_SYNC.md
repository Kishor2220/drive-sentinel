# Optional PostgreSQL synchronization

SQLite remains the local, offline-first source of truth. PostgreSQL synchronization is optional and never gates capture, session control, or report access.

Set `DRIVE_SENTINEL_POSTGRES_DSN` only in the local process environment, install the optional `psycopg` package in the local virtual environment, then end a session and use `POST /api/report/{session_id}/sync`. The endpoint accepts only an ended report whose event chain, evidence, and Ed25519 checkpoint are valid. It returns `503` when no DSN or driver is configured, and `422` for a running or unverified report.

Replication creates `drive_sentinel_events` and inserts rows with the stable `session_id:seq` event ID. Repeating the same synchronization is idempotent. It is not a cloud feature; protect the database, DSN, and participant data as local sensitive records. A real local PostgreSQL connectivity exercise remains pending because no DSN or credentials were supplied for this project.
