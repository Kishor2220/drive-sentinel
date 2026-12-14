"""Per-process credential for the loopback examiner console."""
import base64
from collections import deque
import tempfile
import os
import secrets
import time

from starlette.responses import PlainTextResponse


class LocalAccess:
    def __init__(self, app, *, root):
        self.app = app
        self.root = root
        self.tickets = {}
        self.failures = deque(maxlen=12)
        self.expires = 0.
        self.generation = 0

    def rotate(self):
        password = secrets.token_urlsafe(32)
        # Replace the credential only after a complete private file has been written.
        fd, name = tempfile.mkstemp(dir=self.root, prefix=".examiner-", suffix=".tmp")
        try:
            with os.fdopen(fd, "w") as out:
                out.write(password)
                out.flush()
                os.fsync(out.fileno())
            os.replace(name, self.root / "examiner-password.txt")
        finally:
            if os.path.exists(name):
                os.unlink(name)
        self.expires = time.monotonic() + 8 * 3600
        self.generation += 1
        self.tickets.clear()
        self.failures.clear()
        self.basic = b"Basic " + base64.b64encode(("examiner:" + password).encode())
        del password

    async def __call__(self, scope, receive, send):
        if scope["type"] == "lifespan":
            self.root.mkdir(mode=0o700, parents=True, exist_ok=True)
            self.rotate()
            return await self.app(scope, receive, send)
        if time.monotonic() >= self.expires:
            self.rotate()
        scope["examiner_expires"] = self.expires
        headers = dict(scope["headers"])
        now = time.monotonic()
        while self.failures and now - self.failures[0] >= 60:
            self.failures.popleft()
        if headers.get(b"authorization") and len(self.failures) == self.failures.maxlen:
            if scope["type"] == "websocket":
                return await send({"type":"websocket.close", "code":1008})
            return await PlainTextResponse("Too many attempts", 429, headers={"Retry-After":"60"})(scope, receive, send)
        basic = secrets.compare_digest(headers.get(b"authorization", b""), self.basic)
        protocols = scope.get("subprotocols", [])
        ticket_ok = (scope["type"] == "websocket" and len(protocols) == 2
                     and protocols[0] == "ds-auth" and self.tickets.pop(protocols[1], 0) > now)
        if not basic and not ticket_ok:
            if headers.get(b"authorization"):
                self.failures.append(now)
            if scope["type"] == "websocket":
                return await send({"type":"websocket.close", "code":1008})
            response = PlainTextResponse("Use examiner and the password in the local runtime directory.", 401,
                headers={"WWW-Authenticate": 'Basic realm="Drive Sentinel"', "Cache-Control":"no-store"})
            return await response(scope, receive, send)
        if scope["type"] == "http" and scope["path"] == "/api/ws-ticket":
            from starlette.responses import JSONResponse
            self.tickets = {key:end for key,end in self.tickets.items() if end > now}
            if len(self.tickets) >= 128:
                return await PlainTextResponse("Retry shortly", 429)(scope, receive, send)
            ticket = secrets.token_urlsafe(32)
            self.tickets[ticket] = now + 10
            return await JSONResponse({"ticket":ticket}, headers={"Cache-Control":"no-store"})(scope, receive, send)
        await self.app(scope, receive, send)
