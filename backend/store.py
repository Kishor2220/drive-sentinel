import base64
import hashlib
import json
import os
import sqlite3
import threading
import time
from datetime import datetime, timezone
from pathlib import Path
from uuid import uuid4
from . import replay
from .privacy import protect, unprotect, decode_vector

from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey


def utc():
    return datetime.now(timezone.utc).isoformat(timespec="milliseconds").replace("+00:00", "Z")


def canonical(obj):
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode()


def digest(event):
    return hashlib.sha256(canonical(event)).hexdigest()


class Conflict(ValueError):
    pass


class Store:
    def __init__(self, root, clock=None):
        root = Path(root)
        root.mkdir(parents=True, exist_ok=True, mode=0o700)
        self.clock = clock or time.monotonic_ns
        self.lock = threading.RLock()
        path = root / "checkpoint-key.pem"
        database = root / "sessions.sqlite3"
        if database.exists() and database.stat().st_size and not path.is_file():
            raise RuntimeError("Signing key missing. Restore the matching protected backup before startup.")
        if path.exists() and (not database.is_file() or not database.stat().st_size):
            raise RuntimeError("Ledger missing. Restore its protected backup before startup.")
        self.db = sqlite3.connect(database, check_same_thread=False)
        try:
            self._initialize(root)
        except BaseException:
            self.db.close()
            raise

    def _initialize(self, root):
        self.db.execute("PRAGMA secure_delete=ON")
        self.db.row_factory = sqlite3.Row
        self.db.execute("PRAGMA foreign_keys=ON")
        self.db.execute("PRAGMA journal_mode=WAL")
        path = root / "checkpoint-key.pem"
        if path.exists():
            self.key = serialization.load_pem_private_key(unprotect(path.read_bytes()), password=None)
        else:
            self.key = Ed25519PrivateKey.generate()
            with os.fdopen(os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600), "wb") as fp:
                fp.write(protect(self.key.private_bytes(serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8, serialization.NoEncryption())))
        self.pub = self.key.public_key()
        self.db.executescript("""
        CREATE TABLE IF NOT EXISTS sessions (
          id TEXT PRIMARY KEY, status TEXT NOT NULL, elapsed_ms INTEGER NOT NULL, started_at TEXT NOT NULL,
          final_seq INTEGER, final_hash TEXT, final_sig TEXT
        );
        CREATE UNIQUE INDEX IF NOT EXISTS one_open_session ON sessions ((1)) WHERE status IN ('running','paused');
        CREATE TABLE IF NOT EXISTS events (
          session_id TEXT NOT NULL REFERENCES sessions(id), seq INTEGER NOT NULL,
          body TEXT NOT NULL, hash TEXT NOT NULL, PRIMARY KEY (session_id,seq)
        );
        CREATE TABLE IF NOT EXISTS evidence_jpegs (
          session_id TEXT NOT NULL, pedal_seq INTEGER NOT NULL, camera TEXT NOT NULL,
          jpeg BLOB NOT NULL, PRIMARY KEY (session_id,pedal_seq,camera),
          FOREIGN KEY (session_id,pedal_seq) REFERENCES events(session_id,seq)
        );
        CREATE TABLE IF NOT EXISTS candidates (
          id TEXT PRIMARY KEY, display_name TEXT NOT NULL, consented_at TEXT NOT NULL,
          created_at TEXT NOT NULL, deleted_at TEXT
        );
        CREATE TABLE IF NOT EXISTS face_embeddings (
          candidate_id TEXT NOT NULL REFERENCES candidates(id), ordinal INTEGER NOT NULL,
          vector TEXT NOT NULL, quality TEXT NOT NULL, created_at TEXT NOT NULL,
          PRIMARY KEY(candidate_id, ordinal)
        );
        CREATE TABLE IF NOT EXISTS authentication_events (
          id TEXT PRIMARY KEY, candidate_id TEXT REFERENCES candidates(id), at TEXT NOT NULL,
          result TEXT NOT NULL, similarity REAL, detail TEXT NOT NULL
        );
        CREATE TABLE IF NOT EXISTS identity_events (
          id TEXT PRIMARY KEY, session_id TEXT REFERENCES sessions(id), candidate_id TEXT REFERENCES candidates(id), at TEXT NOT NULL,
          state TEXT NOT NULL, similarity REAL, confirmed INTEGER NOT NULL, detail TEXT NOT NULL
        );
        """)
        columns = {row[1] for row in self.db.execute("PRAGMA table_info(identity_events)")}
        if "session_id" not in columns:
            self.db.execute("ALTER TABLE identity_events ADD COLUMN session_id TEXT REFERENCES sessions(id)")
        self.anchor = None
        self.pedals = dict(brake=False, clutch=False)
        with self.lock, self.db:
            row = self.current()
            if row and row["status"] == "running":
                last = self.db.execute("SELECT body FROM events WHERE session_id=? ORDER BY seq DESC LIMIT 1", (row["id"],)).fetchone()
                try:
                    ms = max(row["elapsed_ms"], json.loads(last[0])["elapsed_ms"] if last else 0)
                except (ValueError, TypeError, KeyError):
                    ms = row["elapsed_ms"]
                # After a process exit the in-memory frame buffer is gone. Resolve
                # durable requests without fabricating evidence or losing the signed chain.
                events = [self.display_event(rec) for rec in self.rows(row["id"])]
                resolved = {event["payload"]["pedal_seq"] for event in events
                            if event.get("kind") == "camera_evidence_linked"}
                for event in events:
                    if event.get("kind") in ("pedal_pressed","pedal_released") and "evidence_request" in event["payload"] and event["seq"] not in resolved:
                        self.append(row["id"],"camera_evidence_linked",ms,{"pedal_seq":event["seq"],
                            "links":[{"camera":cam,"status":"missing","reason":"process_recovery"} for cam in ("driver","cabin")]})
                self.db.execute("UPDATE sessions SET status='paused',elapsed_ms=? WHERE id=?", (ms, row["id"]))
                self.append(row["id"], "session_recovered", ms, {"reason":"Previous process stopped; paused at last durable event."})

    def current(self):
        return self.db.execute("SELECT * FROM sessions ORDER BY rowid DESC LIMIT 1").fetchone()

    def candidates(self):
        rows = self.db.execute("SELECT id,display_name,consented_at,created_at FROM candidates WHERE deleted_at IS NULL ORDER BY created_at DESC").fetchall()
        return [{**dict(row), "enrollment_samples": self.db.execute("SELECT count(*) FROM face_embeddings WHERE candidate_id=?", (row["id"],)).fetchone()[0]} for row in rows]

    def history(self, query="", status=""):
        query = str(query or "").strip().casefold()
        rows = self.db.execute("SELECT * FROM sessions ORDER BY rowid DESC LIMIT 100").fetchall()
        result = []
        for row in rows:
            names = [rec[0] for rec in self.db.execute("SELECT DISTINCT c.display_name FROM identity_events i JOIN candidates c ON c.id=i.candidate_id WHERE i.session_id=?", (row["id"],))]
            item = self.summary(row) | {"candidates": names}
            haystack = " ".join([item["id"], item["status"], *names]).casefold()
            if (not status or item["status"] == status) and (not query or query in haystack): result.append(item)
        return result

    def register_candidate(self, display_name, consent, observation):
        if not isinstance(display_name, str) or not (1 <= len(display_name.strip()) <= 120):
            raise Conflict("Candidate name must contain 1 to 120 characters.")
        if consent is not True:
            raise Conflict("Explicit local biometric-processing consent is required.")
        if not isinstance(observation.embedding, list) or not observation.embedding:
            raise Conflict("A usable facial enrollment sample is required.")
        candidate_id, now = str(uuid4()), utc()
        with self.lock, self.db:
            self.db.execute("INSERT INTO candidates VALUES(?,?,?,?,NULL)", (candidate_id, display_name.strip(), now, now))
            self.db.execute("INSERT INTO face_embeddings VALUES(?,?,?,?,?)", (candidate_id, 1, protect(canonical(observation.embedding)).decode(), canonical(observation.quality).decode(), now))
        return next(item for item in self.candidates() if item["id"] == candidate_id)

    def authenticate(self, candidate_id, observation, similarity, threshold):
        candidate = self.db.execute("SELECT id,display_name FROM candidates WHERE id=? AND deleted_at IS NULL", (candidate_id,)).fetchone()
        if not candidate:
            raise KeyError(candidate_id)
        result = "authenticated" if similarity >= threshold else "not_matched"
        event = {"quality": observation.quality, "threshold": threshold}
        with self.lock, self.db:
            self.db.execute("INSERT INTO authentication_events VALUES(?,?,?,?,?,?)", (str(uuid4()), candidate_id, utc(), result, similarity, canonical(event).decode()))
        return {"candidate": dict(candidate), "result": result, "similarity": round(similarity, 4), "threshold": threshold, "advisory": "Examiner review required; this result never automatically fails a candidate."}

    def enrollment_vectors(self, candidate_id):
        return [decode_vector(row[0]) for row in self.db.execute("SELECT vector FROM face_embeddings WHERE candidate_id=? ORDER BY ordinal", (candidate_id,))]

    def delete_candidate(self, candidate_id):
        with self.lock, self.db:
            result = self.db.execute("UPDATE candidates SET deleted_at=? WHERE id=? AND deleted_at IS NULL", (utc(), candidate_id))
            self.db.execute("DELETE FROM face_embeddings WHERE candidate_id=?", (candidate_id,))
        if not result.rowcount:
            raise KeyError(candidate_id)

    def record_identity(self, candidate_id, status):
        detail = {key:value for key, value in status.items() if key not in {"candidate_id", "state", "similarity", "confirmed"}}
        with self.lock, self.db:
            active = self.current()
            session_id = active["id"] if active and active["status"] == "running" else None
            self.db.execute("INSERT INTO identity_events(id,session_id,candidate_id,at,state,similarity,confirmed,detail) VALUES(?,?,?,?,?,?,?,?)", (str(uuid4()), session_id, candidate_id, utc(), status["state"],
                            status.get("similarity"), int(bool(status.get("confirmed"))), canonical(detail).decode()))
            if session_id:
                self.append(session_id, "identity_state_changed", self.elapsed(active), {
                    "candidate_id": candidate_id, "state": status["state"],
                    "confirmed": bool(status.get("confirmed")), "similarity": status.get("similarity"),
                    "consecutive": status.get("consecutive", 0), "required": status.get("required"),
                    "advisory": True,
                })

    def record_liveness(self, status):
        """Append the small, advisory challenge transition to a live session."""
        kinds = {"preparing": "liveness_challenge_started", "completed": "liveness_challenge_completed",
                 "timed_out": "liveness_challenge_timed_out"}
        kind = kinds.get(status.get("state"))
        if not kind:
            return
        with self.lock, self.db:
            active = self.current()
            if active and active["status"] == "running":
                self.append(active["id"], kind, self.elapsed(active), {
                    "challenge": status.get("challenge"), "state": status.get("state"),
                    "progress": status.get("progress", 0), "advisory": True,
                })

    def record_intervention(self, status, frames=()):
        """Record state transitions, never a per-frame biometric trace."""
        with self.lock, self.db:
            active = self.current()
            if active and active["status"] == "running":
                payload = {
                    "state": status.get("state"), "zone": status.get("zone"),
                    "detected_hands": status.get("detected_hands"),
                    "extra_hands": status.get("extra_hands"),
                    "instructor_zone": status.get("instructor_zone"),
                    "reason": status.get("reason"),
                    "instructor_zones": status.get("instructor_zones", []),
                    "review_zones": status.get("review_zones", []),
                    "pose_status": status.get("pose_status"),
                    "consecutive": status.get("consecutive", 0), "ownership": "uncertain", "advisory": True,
                }
                if status.get("image_unavailable"):
                    payload["image_unavailable"] = True
                if frames:
                    payload["frames"] = replay.manifest(frames, frames[-1].received_ns)
                seq, _ = self.append(active["id"], "cabin_zone_state_changed", self.elapsed(active), payload)
                self._insert_replay(active["id"], seq, frames)
                return seq

    def _insert_replay(self, sid, seq, frames):
        # The existing evidence table is keyed by session, event and media slot.
        self.db.executemany("INSERT INTO evidence_jpegs VALUES(?,?,?,?)",
                            ((sid, seq, f"replay_{i}", f.jpeg) for i, f in enumerate(frames)))

    def finish_replay(self, sid, incident_seq, trigger, frames):
        with self.lock, self.db:
            row = self.current()
            if not row or row["status"] != "running" or row["id"] != sid:
                raise Conflict("Replay belongs to a different session.")
            seq, _ = self.append(sid, "cabin_replay_saved", self.elapsed(row), {
                "incident_seq": incident_seq, "frames": replay.manifest(frames, trigger)})
            self._insert_replay(sid, seq, frames)

    def replay_image(self, sid, seq, index):
        if not 0 <= index < 13:
            return None
        with self.lock:
            row = self.db.execute(
                "SELECT e.body,e.hash,m.jpeg FROM events e JOIN evidence_jpegs m "
                "ON m.session_id=e.session_id AND m.pedal_seq=e.seq "
                "WHERE e.session_id=? AND e.seq=? AND m.camera=?",
                (sid, seq, f"replay_{index}")).fetchone()
            if not row:
                return None
            try:
                body = json.loads(row["body"])
                if (digest(body) == row["hash"] and body["session_id"] == sid and body["seq"] == seq
                        and body["kind"] in ("cabin_zone_state_changed", "cabin_replay_saved")
                        and body["payload"]["frames"][index]["sha256"] == hashlib.sha256(row["jpeg"]).hexdigest()):
                    return row["jpeg"]
            except (TypeError, ValueError, KeyError, IndexError):
                return None

    def elapsed(self, row, now=None):
        if row["status"] == "running" and self.anchor is not None:
            return row["elapsed_ms"] + max(0, ((self.clock() if now is None else now) - self.anchor) // 1_000_000)
        return row["elapsed_ms"]

    def summary(self, row):
        return {k: row[k] for k in ("id","status","started_at")} | {"elapsed_ms": self.elapsed(row)}

    def append(self, session_id, kind, ms, payload):
        last = self.db.execute("SELECT seq,hash FROM events WHERE session_id=? ORDER BY seq DESC LIMIT 1", (session_id,)).fetchone()
        body = {"session_id": session_id, "seq": last["seq"]+1 if last else 1, "at":utc(), "kind":kind,
                "elapsed_ms":ms, "payload":payload, "prev_hash": last["hash"] if last else "0"*64}
        h = digest(body)
        self.db.execute("INSERT INTO events VALUES(?,?,?,?)", (session_id, body["seq"], canonical(body).decode(), h))
        return body["seq"], h

    @staticmethod
    def checkpoint(id, seq, h):
        return canonical({"version":1,"session_id":id,"seq":seq,"head":h,"status":"ended"})

    def transition(self, action):
        with self.lock:
            row = self.current()
            old = row["status"] if row else None
            now = self.clock()
            if action == "start":
                if old in ("running","paused"):
                    raise Conflict("End the existing session first.")
                id = str(uuid4())
                started = utc()
                with self.db:
                    self.db.execute("INSERT INTO sessions(id,status,elapsed_ms,started_at) VALUES(?,?,?,?)",(id,"running",0,started))
                    self.append(id, "session_started", 0, {"started_at":started})
                self.anchor = now
                self.pedals = dict(brake=False,clutch=False)
            else:
                if old not in {"pause":{"running"},"resume":{"paused"},"end":{"running","paused"}}.get(action, set()):
                    raise Conflict("That action is not valid for the current session.")
                id, ms = row["id"], self.elapsed(row)
                status = {"pause":"paused","resume":"running","end":"ended"}[action]
                with self.db:
                    if action != "resume":
                        for pedal, pressed in self.pedals.items():
                            if pressed:
                                self.append(id,"pedal_released",ms,{"source":"simulated","pedal":pedal,"pressed":False,"automatic":True})
                    seq,h = self.append(id,"session_"+status,ms,{})
                    if status == "ended":
                        sig = base64.b64encode(self.key.sign(self.checkpoint(id,seq,h))).decode()
                        self.db.execute("UPDATE sessions SET final_seq=?,final_hash=?,final_sig=? WHERE id=?", (seq,h,sig,id))
                    self.db.execute("UPDATE sessions SET elapsed_ms=?,status=? WHERE id=?", (ms,status,id))
                self.anchor = now if status == "running" else None
                if status != "running":
                    self.pedals = dict(brake=False,clutch=False)
            return self.state()

    def pedal(self, pedal, pressed, occurred_ns=None, evidence_request=None, source="simulated"):
        with self.lock:
            row = self.current()
            if not row or row["status"] != "running":
                raise Conflict("Start or resume a session before sending a simulated pedal event.")
            if pressed != self.pedals[pedal]:
                payload = {"source":source,"pedal":pedal,"pressed":pressed}
                if evidence_request is not None:
                    payload["evidence_request"] = evidence_request
                with self.db:
                    self.append(row["id"], "pedal_pressed" if pressed else "pedal_released",
                                self.elapsed(row, occurred_ns), payload)
                self.pedals[pedal] = pressed
            return self.state()

    def rows(self, id):
        return self.db.execute("SELECT seq,body,hash FROM events WHERE session_id=? ORDER BY seq", (id,)).fetchall()

    def state(self):
        with self.lock:
            row = self.current()
            raw = self.db.execute("SELECT body,hash FROM events WHERE session_id=? ORDER BY seq DESC LIMIT 200", (row["id"],)).fetchall() if row else []
            events = self.attach_evidence([self.display_event(e) for e in reversed(raw)], row) if row else []
            history = self.db.execute("SELECT * FROM sessions WHERE status='ended' ORDER BY rowid DESC LIMIT 50").fetchall()
            return {"session": self.summary(row) if row else None, "events":events,
                    "pedals":dict(self.pedals), "identity":"Not connected",
                    "cameras":{"driver":{"status":"not connected"}, "cabin":{"status":"not connected"}},
                    "clock_at":utc(), "history":[self.summary(r) for r in history]}

    @staticmethod
    def display_event(e):
        try:
            body = json.loads(e["body"])
            if isinstance(body,dict):
                return {**body, "hash":e["hash"]}
        except ValueError:
            pass
        return {"kind":"unreadable_event","payload":{},"hash":e["hash"]}

    def save_evidence(self, id, seq, links, pictures):
        with self.lock, self.db:
            row = self.current()
            if not row or row["id"] != id or row["status"] != "running":
                raise Conflict("Evidence can only be added to its running session.")
            for camera, jpeg in pictures.items():
                self.db.execute("INSERT INTO evidence_jpegs VALUES(?,?,?,?)", (id,seq,camera,jpeg))
            self.append(id,"camera_evidence_linked",self.elapsed(row),{"pedal_seq":seq,"links":links})

    def attach_evidence(self, events, row):
        replay.attach(events, row["id"])
        links = {}
        for event in events:
            p = event.get("payload")
            if event.get("kind") == "camera_evidence_linked" and isinstance(p,dict) and type(p.get("pedal_seq")) is int:
                if isinstance(p.get("links"),list):
                    links[p["pedal_seq"]] = [link for link in p["links"] if isinstance(link,dict)]
        for event in events:
            kind, seq = event.get("kind"), event.get("seq")
            if kind not in ("pedal_pressed","pedal_released"):
                continue
            p = event.get("payload")
            requested = isinstance(p,dict) and "evidence_request" in p
            default = ("pending" if row["status"] == "running" else "missing") if requested else "unavailable"
            event["evidence"] = [{**link, "url":f"/api/evidence/{row['id']}/{seq}/{link.get('camera')}"}
                                 if link.get("sha256") and link.get("camera") in ("driver","cabin") else link
                                 for link in links.get(seq, [{"camera":cam,"status":default} for cam in ("driver","cabin")])]
        return events

    def evidence_image(self, id, seq, camera):
        with self.lock:
            row = self.db.execute("SELECT jpeg FROM evidence_jpegs WHERE session_id=? AND pedal_seq=? AND camera=?",
                                  (id,seq,camera)).fetchone()
            if not row:
                return None
            value = hashlib.sha256(row["jpeg"]).hexdigest()
            for rec in self.rows(id):
                event = self.display_event(rec)
                payload = event.get("payload")
                if (event.get("kind")=="camera_evidence_linked" and isinstance(payload,dict) and payload.get("pedal_seq")==seq
                    and isinstance(payload.get("links"),list)):
                    if any(isinstance(link,dict) and link.get("camera")==camera and link.get("sha256")==value for link in payload["links"]):
                        return row["jpeg"]
            return None

    def evidence_integrity(self, id, events):
        expected = {}
        pending = {e.get("seq") for e in events if type(e.get("seq")) is int and e.get("kind") in ("pedal_pressed","pedal_released")
                   and isinstance(e.get("payload"),dict) and "evidence_request" in e["payload"]}
        seen = set()
        for event in events:
            if event.get("kind") != "camera_evidence_linked":
                continue
            payload = event.get("payload")
            if not isinstance(payload,dict) or type(payload.get("pedal_seq")) is not int or not isinstance(payload.get("links"),list):
                return False
            seq = payload["pedal_seq"]
            if seq not in pending or seq in seen or type(event.get("seq")) is not int or seq >= event["seq"]:
                return False
            seen.add(seq)
            cameras = set()
            for link in payload["links"]:
                if not isinstance(link,dict) or link.get("camera") not in ("driver","cabin") or link["camera"] in cameras:
                    return False
                camera = link["camera"]
                cameras.add(camera)
                if link.get("status") in ("matched","approximate") and isinstance(link.get("sha256"), str):
                    expected[(seq,camera)] = link["sha256"]
                elif link.get("status") != "missing" or "sha256" in link:
                    return False
            if cameras != {"driver","cabin"}:
                return False
        if not replay.expected_media(events, expected):
            return False
        actual = {(r["pedal_seq"],r["camera"]):hashlib.sha256(r["jpeg"]).hexdigest()
                  for r in self.db.execute("SELECT pedal_seq,camera,jpeg FROM evidence_jpegs WHERE session_id=?",(id,))}
        return expected == actual and (seen == pending or self.db.execute("SELECT status FROM sessions WHERE id=?", (id,)).fetchone()[0] != 'ended')

    def report(self, id):
        with self.lock:
            row = self.db.execute("SELECT * FROM sessions WHERE id=?", (id,)).fetchone()
            if not row:
                raise KeyError(id)
            records = self.rows(id)
            events = [self.display_event(e) for e in records]
            prev, ms, chain = "0"*64, 0, bool(records)
            for seq, rec in enumerate(records,1):
                try:
                    body = json.loads(rec["body"])
                    t = body["elapsed_ms"]
                    chain = chain and (rec["seq"] == body["seq"] == seq and body["session_id"] == id and
                                       body["prev_hash"] == prev and t >= ms and digest(body) == rec["hash"])
                    prev, ms = rec["hash"], t
                except (ValueError, TypeError, KeyError):
                    chain = False
            first = events[0] if events else {}
            payload = first.get("payload")
            if first.get("kind") != "session_started" or not isinstance(payload, dict) or payload.get("started_at") != row["started_at"]:
                chain = False
            ended = row["status"] == "ended"
            signed = None
            if ended or row["final_sig"] is not None:
                signed = False
                try:
                    self.pub.verify(base64.b64decode(row["final_sig"], validate=True), self.checkpoint(id,len(records),prev))
                    signed = bool(ended and row["final_seq"] == len(records) and row["final_hash"] == prev and
                                  row["elapsed_ms"] == ms and events[-1].get("kind") == "session_ended")
                except (InvalidSignature, ValueError, TypeError, IndexError):
                    pass
            elif events and events[-1].get("kind") == "session_ended":
                chain = False
            media = self.evidence_integrity(id,events)
            integrity = {"valid":bool(chain and media and (signed if ended else signed is None)),
                         "events_checked":len(records), "signature_valid":signed, "evidence_valid":media}
            identity = [dict(evt["payload"], at=evt["at"]) for evt in events
                        if evt.get("kind") == "identity_state_changed" and isinstance(evt.get("payload"), dict)]
            return {"session":self.summary(row), "events":self.attach_evidence(events,row), "integrity":integrity,
                    "identity_observations":identity,
                    "outcome":"Examiner review only; no automated pass or fail.",
                    "simulated_pedal_presses":sum(e.get("kind") == "pedal_pressed" for e in events),
                    "checkpoint": {"seq":row["final_seq"],"head":row["final_hash"],"signature":row["final_sig"],
                                   "public_key":base64.b64encode(self.pub.public_bytes_raw()).decode()}}
