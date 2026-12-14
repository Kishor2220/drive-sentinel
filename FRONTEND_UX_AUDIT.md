# Frontend V2 UX audit

Baseline inspection covered the React entry point, JPEG reader, live socket, access middleware, report and evidence schemas, camera adapters and existing regression suites. A disposable baseline browser exercise exposed horizontal overflow in Test Sessions at 390 px. Baseline mobile navigation also covered the workspace on initial load.

Changes include a responsive navigation drawer, grouped diagnostics, previewable persistent rectangles, a timed display lease, a session picker in evidence, uncertainty labels, human-readable event details and direct candidate selection during monitoring. The global action lock prevents duplicate mutations. A stale report response is discarded when the selected session changes. Authentication expiry clears the workspace. A report's local key cannot independently establish trust in a replaced installation.

During browser testing the report commands overflowed their panel. The corrected layout allows the commands to wrap in the inspector. Exact accessible names were added to the session-state and evidence-category filters. Unsaved navigation closes the mobile drawer before showing the confirmation dialog.

The console retains HTTP Basic and the existing one-time WebSocket ticket. A branded login would require a separate browser session boundary for protected HTML, camera images, reports and sockets. The existing boundary already rotates credentials and throttles login attempts. No passwords or biometric images are saved in browser Web Storage.

Operational limits include the newest 100 sessions from the history endpoint, up to 200 events in a live snapshot, and point-in-time readiness checks. Historical investigation uses the full selected report. A delayed report cannot attest live events added after the integrity check. Optical calibration, independently retained checkpoints, real camera accuracy and a real optional PostgreSQL target require their documented procedures.
