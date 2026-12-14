"""Exercise the production dashboard using a temporary, synthetic-camera console."""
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
from tests.test_camera_integration import FixtureHub, make_frame
from backend.identity import Observation
import cv2
import numpy as np


def produce(hub, stop):
    seq = 0
    while not stop.is_set():
        seq += 1
        for name in ("driver", "cabin"):
            image = np.zeros((180,320,3), np.uint8)
            cv2.rectangle(image,(seq % 180,65),(seq % 180+60,120),(95,125,70),-1)
            cv2.putText(image, "SYNTHETIC TEST / "+name.upper(), (10,28), cv2.FONT_HERSHEY_SIMPLEX, .55,(195,205,215),1)
            ok, jpeg = cv2.imencode(".jpg",image)
            assert ok
            frame = make_frame(name,seq,jpeg=jpeg.tobytes())
            hub.latest[name] = frame
            hub.callback(frame)
        stop.wait(.18)


def main():
    with tempfile.TemporaryDirectory() as root, socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        port = sock.getsockname()[1]
        hub = FixtureHub()
        app = create_app(root, camera_hub=hub)
        stop = threading.Event()
        camera = threading.Thread(target=produce,args=(hub,stop),daemon=True)
        server = uvicorn.Server(uvicorn.Config(app, log_level="warning", access_log=False, timeout_graceful_shutdown=5))
        worker = threading.Thread(target=server.run, kwargs={"sockets":[sock]}, daemon=True)
        worker.start()
        try:
            deadline = time.monotonic() + 15
            while not server.started:
                if not worker.is_alive() or time.monotonic() > deadline:
                    raise RuntimeError("Disposable server failed to start")
                time.sleep(.1)
            app.state.store.register_candidate("Synthetic fixture", True, Observation([0.1, 0.2], {"synthetic":True}))
            camera.start()
            subprocess.run(["node", "visual-check.mjs"], cwd=ROOT/"ui", check=True, timeout=260,
                env=dict(os.environ, DRIVE_SENTINEL_DISPOSABLE="1", DRIVE_SENTINEL_TEST_URL=f"http://127.0.0.1:{port}",
                         DRIVE_SENTINEL_TEST_PASSWORD_FILE=str(Path(root)/"examiner-password.txt")))
        finally:
            stop.set()
            if camera.is_alive():
                camera.join(15)
            server.should_exit = True
            worker.join(60)
            if worker.is_alive():
                raise RuntimeError("Disposable server failed to release its runtime")


if __name__ == "__main__":
    main()
