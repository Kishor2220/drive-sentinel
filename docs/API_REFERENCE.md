# API reference

All endpoints are local FastAPI routes. Session routes are `/api/session/{start|pause|resume|end}`, `/api/pedal`, `/api/state`, `/api/report/{id}`, and `/api/report/{id}/download.json`. Candidate routes are `/api/candidates`, `/api/candidates/{id}/authenticate`, `/api/candidates/{id}` (DELETE), and `/api/identity/select/{id}`. `/api/liveness/challenge` starts an advisory challenge. `/ws` emits complete local state snapshots.
