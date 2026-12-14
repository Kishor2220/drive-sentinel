"""Export and independently verify completed sessions against a retained manifest."""
import argparse
import base64
from contextlib import contextmanager
from hashlib import sha256
import json
import os
import tempfile
from pathlib import Path
import sqlite3
import threading

from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey

from backend.store import Store, canonical
from backend.privacy import unprotect


@contextmanager
def reader(root, public):
    # Store.__init__ performs startup recovery. Offline inspection must be read-only.
    store = object.__new__(Store)
    store.pub = public
    store.lock = threading.RLock()
    store.db = sqlite3.connect((root / "sessions.sqlite3").resolve().as_uri() + "?mode=ro", uri=True)
    store.db.row_factory = sqlite3.Row
    try:
        store.db.execute("BEGIN")
        yield store
    finally:
        store.db.close()


def entry(store, sid):
    report = store.report(sid)
    if not report["integrity"]["valid"] or report["integrity"]["signature_valid"] is not True:
        raise ValueError("Local session integrity failed")
    return {"id":sid, **{k:report["checkpoint"][k] for k in ("seq","head","signature")}}


def export(root, path):
    key = serialization.load_pem_private_key(unprotect((root/"checkpoint-key.pem").read_bytes()), password=None)
    pub = key.public_key()
    raw = pub.public_bytes_raw()
    with reader(root, pub) as store:
        rows = store.db.execute("SELECT id FROM sessions WHERE status='ended' ORDER BY id")
        sessions = [entry(store, row[0]) for row in rows]
    if not sessions:
        raise ValueError("No finalized sessions to anchor")
    body = {"version":1, "public_key":base64.b64encode(raw).decode(), "sessions":sessions}
    manifest = {"body":body, "signature":base64.b64encode(key.sign(canonical(body))).decode()}
    fd, temporary = tempfile.mkstemp(dir=path.parent, prefix=".checkpoint-", suffix=".tmp")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as out:
            json.dump(manifest, out, indent=2)
            out.flush()
            os.fsync(out.fileno())
        if os.name == "nt":
            os.rename(temporary, path)  # Windows refuses an existing destination.
        else:
            os.link(temporary, path)
    finally:
        Path(temporary).unlink(missing_ok=True)
    return sha256(raw).hexdigest()


def verify(root, path, fingerprint):
    manifest = json.loads(path.read_bytes())
    body = manifest["body"]
    raw = base64.b64decode(body["public_key"], validate=True)
    if sha256(raw).hexdigest() != fingerprint.lower():
        raise ValueError("Trusted fingerprint mismatch")
    public = Ed25519PublicKey.from_public_bytes(raw)
    public.verify(base64.b64decode(manifest["signature"], validate=True), canonical(body))
    if body["version"] != 1 or not body["sessions"]:
        raise ValueError("Invalid manifest")
    with reader(root, public) as store:
        for expected in body["sessions"]:
            if entry(store, expected["id"]) != expected:
                raise ValueError("Retained checkpoint differs from database")
    return len(body["sessions"])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    for name in ("verify","export"):
        sub = commands.add_parser(name)
        sub.add_argument("runtime", type=Path)
        sub.add_argument("manifest", type=Path)
        if name == "verify":
            sub.add_argument("--fingerprint", required=True)
    args = parser.parse_args()
    try:
        if args.command == "export":
            print("Public key SHA-256:", export(args.runtime, args.manifest))
        else:
            print("Externally anchored sessions verified:", verify(args.runtime, args.manifest, args.fingerprint))
    except (KeyError, IndexError, ValueError, TypeError, OSError, sqlite3.Error, InvalidSignature):
        parser.exit(1, "Checkpoint operation failed. Check the trusted inputs and database integrity.\n")


if __name__ == "__main__":
    main()
