"""Optional idempotent PostgreSQL replica for completed local reports.

The SQLite ledger remains authoritative and fully offline-capable.
"""
from __future__ import annotations
import json

class SyncUnavailable(RuntimeError): pass
class SyncRejected(ValueError): pass

class PostgresSync:
    def __init__(self, dsn, connect=None):
        self.dsn, self._connect = dsn, connect
    def _connection(self):
        if not self.dsn: raise SyncUnavailable("PostgreSQL is not configured.")
        if self._connect: return self._connect(self.dsn)
        try:
            import psycopg
            return psycopg.connect(self.dsn)
        except ImportError as exc:
            raise SyncUnavailable("Install the optional psycopg dependency to enable PostgreSQL sync.") from exc
    def sync_report(self, report):
        session = report["session"]; rows = report["events"]
        integrity = report.get("integrity", {})
        if session.get("status") != "ended":
            raise SyncRejected("Only completed local sessions can be synchronized.")
        if integrity.get("valid") is not True or integrity.get("signature_valid") is not True:
            raise SyncRejected("Verify the local signed report before synchronization.")
        with self._connection() as conn, conn.cursor() as cur:
            cur.execute("CREATE TABLE IF NOT EXISTS drive_sentinel_events (event_id TEXT PRIMARY KEY, session_id TEXT NOT NULL, seq INTEGER NOT NULL, body JSONB NOT NULL, hash TEXT NOT NULL, synced_at TIMESTAMPTZ NOT NULL DEFAULT now(), UNIQUE(session_id,seq))")
            for event in rows:
                event_id = f"{session['id']}:{event['seq']}"
                body = json.dumps(event, separators=(",",":"))
                cur.execute("INSERT INTO drive_sentinel_events(event_id,session_id,seq,body,hash) VALUES(%s,%s,%s,%s::jsonb,%s) ON CONFLICT(event_id) DO NOTHING", (event_id, session["id"], event["seq"], body, event["hash"]))
                # An identical retry is harmless; a conflicting replica is not.
                # Lock the row until commit, and compare JSONB semantically.
                cur.execute("SELECT session_id = %s AND seq = %s AND body = %s::jsonb AND hash = %s FROM drive_sentinel_events WHERE event_id = %s FOR SHARE", (session["id"], event["seq"], body, event["hash"], event_id))
                if cur.fetchone() != (True,):
                    raise SyncRejected("Replica event conflicts with the local signed report.")
        return {"status":"synced", "session_id":session["id"], "events":len(rows)}
