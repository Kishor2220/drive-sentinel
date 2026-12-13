"""Per-process credential for the loopback examiner console."""
import base64
import os
import secrets
import time

from starlette.responses import PlainTextResponse


class LocalAccess:
    def __init__(self, app, *, root):
        self.app = app
        self.root = root
        self.tickets = {}
        password = secrets.token_urlsafe(32)
        self.basic = b"Basic " + base64.b64encode(("examiner:" + password).encode())
        self.password = password

    async def __call__(self, scope, receive, send):
        if scope["type"] == "lifespan":
            self.root.mkdir(mode=0o700, parents=True, exist_ok=True)
            path = self.root / "examiner-password.txt"
            with os.fdopen(os.open(path, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600), "w") as out:
                out.write(self.password)
            return await self.app(scope, receive, send)
        headers = dict(scope["headers"])
        basic = secrets.compare_digest(headers.get(b"authorization", b""), self.basic)
        now = time.monotonic()
        protocols = scope.get("subprotocols", [])
        ticket_ok = (scope["type"] == "websocket" and len(protocols) == 2
                     and protocols[0] == "ds-auth" and self.tickets.pop(protocols[1], 0) > now)
        if not basic and not ticket_ok:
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
