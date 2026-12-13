# Architecture

Solid arrows are implemented in this milestone. Dashed arrows are planned integrations.

```mermaid
flowchart LR
    UI["Examiner console: React/Tailwind"] -->|"HTTP actions"| API["FastAPI"]
    API -->|"WebSocket snapshots"| UI
    API --> CORE["Session engine / laptop clock"]
    CORE --> DB[("SQLite: append-only event interface")]
    CORE --> SIG["Ed25519 final checkpoint"]
    TEST["Synthetic replay fixture"] --> MATCH["Pure synchronization matcher"]
    CORE -.-> MATCH
    CAM["Webcam and phone adapters"] -.-> MATCH
    CV["YuNet, SFace, liveness, MediaPipe"] -.-> CORE
    MATCH -.-> EVID["Local timestamp-linked evidence"]
    DB -.-> OUTBOX["Idempotent backup/outbox"]
    OUTBOX -.-> PG[("Local PostgreSQL")]
```

## Time and ordering

- A single backend process owns session state. `monotonic_ns()` supplies elapsed time; UTC wall time is for display and audit context, not for elapsed or duration calculations.
- Pausing freezes the active elapsed clock. On restart, an interrupted session pauses at its last durable event; time between that event and the crash is not reconstructed. The latest 200 events appear in the live snapshot; reports query the full ledger.
- Camera follow-up: capture and receipt times are different. Keep both, plus camera/session/frame ID, time basis and uncertainty. Phone frames with receipt-only timestamps can be displayed but aren't exact evidence. Map remote capture time to the laptop only if the handset exposes a stable capture clock with measurable offset and drift.
- Replay matches each camera independently by nearest in-window capture time. Event ID stays stable while pending evidence becomes matched, and unmatched evidence becomes missing at finalization. Never bind frames across sessions. An event never appears twice because a frame arrives late. Current replay uses a 250 ms fixture, **not a production accuracy claim**. Future test: film the same visual cue from both cameras repeatedly, report median, p95, worst skew and dropped frames, then choose the evidence window based on observed measurements. Also measure receipt-to-display separately.

## Audit model

Each event stores a canonical JSON body with its session ID, sequence, UTC time, elapsed milliseconds, type, payload and previous hash. The server signs the end-of-session checkpoint, committing to session ID, event count and chain head. The report checks order, links, hashes and the final signature. An in-progress chain has no final signature yet. The running demo stores its private key locally without a passphrase, using restrictive file creation on systems that support POSIX permissions. Keep it in an account-private folder on Windows and never share it. A local signing key does not protect against a fully compromised machine, rollback of a complete signed snapshot, or deleted sessions. Multi-session independent anchoring and key separation are later work.

## Privacy and safety

- Prototype only. Use the stationary bench setup with explicit participant consent. No verification against public or real applicant databases.
- One-to-one verification against the enrolled candidate; no face search. Plan local-only encrypted templates, ephemeral frame buffers, short configurable retention and participant deletion. A face embedding is biometric data, not an anonymous substitute for a face image.
- Low confidence, missing camera, ambiguous hand position, or liveness uncertainty should request review, not a verdict. A challenge such as blinking or turning is a **basic demo**, not proven anti-spoofing.
- Phone adapter must be explicitly configured for the known device; no arbitrary browser-provided stream URLs, credentials in logs, public forwarding, or changes to vehicle wiring. Identify any emergency intervention as an examiner-review flag, not cheating.
- SQLite is the edge source of truth. PostgreSQL must never gate capture; later replicate via an outbox keyed by session ID and sequence, retry safely and verify hashes after sync.

## Audited runtime boundaries

The production console authenticates reads, writes, downloads and WebSocket upgrades. Driver inference, candidate selection, session changes and snapshot publication share a lock. Camera URL acquisition reads a bounded multipart JPEG stream directly from its configured IPv4 endpoint. The child process watchdog supervises connection and decoder stalls. See ../THREAT_MODEL.md for key custody and timing assumptions.
