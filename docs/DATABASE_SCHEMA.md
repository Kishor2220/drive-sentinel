# Database schema

SQLite is authoritative and offline-first. `sessions` and canonical `events` form the signed event chain; `evidence_jpegs` holds selected hashed event evidence. `candidates`, `face_embeddings`, `authentication_events`, and `identity_events` hold local candidate/audit data. Candidate deletion removes embeddings. Optional PostgreSQL uses idempotent `session_id:seq` event replication only.
