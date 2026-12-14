"""Exercise the production dashboard using a temporary, camera-disabled console."""
import os
from pathlib import Path
import socket
import subprocess
import sys
import tempfile
import threading
import time

import uvicorn

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from backend.app import create_app
from backend.cameras import CameraHub


def main():
    with tempfile.TemporaryDirectory() as root, socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        port = sock.getsockname()[1]
        app = create_app(root, camera_hub=CameraHub(None, None))
        server = uvicorn.Server(uvicorn.Config(app, log_level="warning", access_log=False))
        worker = threading.Thread(target=server.run, kwargs={"sockets":[sock]}, daemon=True)
        worker.start()
        try:
            deadline = time.monotonic() + 15
            while not server.started:
                if not worker.is_alive() or time.monotonic() > deadline:
                    raise RuntimeError("Disposable server failed to start")
                time.sleep(.1)
            subprocess.run(["node", "visual-check.mjs"], cwd=ROOT/"ui", check=True, timeout=150,
                env=dict(os.environ, DRIVE_SENTINEL_DISPOSABLE="1", DRIVE_SENTINEL_TEST_URL=f"http://127.0.0.1:{port}",
                         DRIVE_SENTINEL_TEST_PASSWORD_FILE=str(Path(root)/"examiner-password.txt")))
        finally:
            server.should_exit = True
            worker.join(15)


if __name__ == "__main__":
    main()
