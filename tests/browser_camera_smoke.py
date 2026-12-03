"""Opt-in Browser + FastAPI + real OpenCV transport test with synthetic local MJPEG only.

Run from repository root: python -m tests.browser_camera_smoke
"""
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import os
import tempfile
import threading
import time

import cv2
import numpy as np
import uvicorn
from playwright.sync_api import expect, sync_playwright

from backend.app import create_app
from backend.cameras import CameraHub


def smoke():
    jpeg = {}
    for name,color in {"driver":(25,25,220),"cabin":(25,220,25)}.items():
        ok, raw = cv2.imencode(".jpg", np.full((120,160,3),color,dtype=np.uint8))
        assert ok
        jpeg[name] = raw.tobytes()
    enabled = threading.Event()
    enabled.set()

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *_):
            pass

        def do_GET(self):
            name = self.path.strip("/")
            if name not in jpeg or (name=="cabin" and not enabled.is_set()):
                return self.send_error(503)
            self.send_response(200)
            self.send_header("Content-Type","multipart/x-mixed-replace; boundary=frame")
            self.end_headers()
            payload = jpeg[name]
            try:
                while enabled.is_set() or name=="driver":
                    self.wfile.write(b"--frame\r\nContent-Type: image/jpeg\r\nContent-Length: "
                                     + str(len(payload)).encode() + b"\r\n\r\n" + payload + b"\r\n")
                    self.wfile.flush()
                    time.sleep(.05)
            except OSError:
                pass

    with ThreadingHTTPServer(("127.0.0.1",0),Handler) as streams, tempfile.TemporaryDirectory() as folder:
        http = threading.Thread(target=streams.serve_forever,daemon=True)
        http.start()
        # Test-only sources bypass the production private-LAN resolver.
        hub = CameraHub(driver=f"http://127.0.0.1:{streams.server_port}/driver",
                        cabin=f"http://127.0.0.1:{streams.server_port}/cabin",
                        stale_s=.8,retry_s=.2)
        app = create_app(folder,camera_hub=hub,calibration={})
        server = uvicorn.Server(uvicorn.Config(app,host="127.0.0.1",port=8000,log_level="error"))
        web = threading.Thread(target=server.run,daemon=True)
        web.start()
        try:
            limit = time.monotonic()+8
            while not server.started and web.is_alive() and time.monotonic()<limit:
                time.sleep(.05)
            assert server.started
            with sync_playwright() as p:
                chrome = p.chromium.launch(executable_path=os.environ.get("CHROMIUM_PATH"))
                page = chrome.new_page(viewport={"width":390,"height":844})
                errors = []
                page.on("pageerror",lambda exc:errors.append(str(exc)))
                page.goto("http://127.0.0.1:8000")
                driver = page.get_by_role("img",name="Driver camera live feed")
                cabin = page.get_by_role("img",name="Cabin camera live feed")
                expect(driver).to_be_visible(timeout=15000)
                expect(cabin).to_be_visible(timeout=15000)
                assert driver.evaluate("(img) => img.complete && img.naturalWidth > 0")
                assert cabin.evaluate("(img) => img.complete && img.naturalWidth > 0")
                page.get_by_role("button",name="Start session").click()
                # Let the active session collect a driver frame before the event.
                page.wait_for_timeout(200)
                page.get_by_role("button",name="Brake: Released").click()
                page.get_by_role("button",name="Pedal pressed",exact=False).first.click()
                expect(page.get_by_role("img",name="Driver camera evidence")).to_be_visible(timeout=10000)
                expect(page.get_by_role("img",name="Cabin camera evidence")).to_be_visible(timeout=10000)
                enabled.clear()
                expect(cabin).to_have_count(0,timeout=10000)
                expect(driver).to_be_visible()
                expect(page.get_by_role("button",name="Clutch: Released")).to_be_enabled()
                enabled.set()
                expect(cabin).to_be_visible(timeout=15000)
                page.get_by_role("button",name="Pause",exact=True).click()
                page.get_by_role("button",name="Resume",exact=True).click()
                page.get_by_role("button",name="End session").click()
                page.reload()
                page.get_by_role("button",name="· Ended ·",exact=False).click()
                expect(page.get_by_text("Integrity valid",exact=True)).to_be_visible()
                page.get_by_role("article").get_by_role("button",name="Pedal pressed",exact=False).first.click()
                expect(page.get_by_role("article").get_by_role("img",name="Cabin camera evidence")).to_be_visible()
                assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
                assert not errors, errors
                chrome.close()
        finally:
            server.should_exit=True
            web.join(timeout=10)
            streams.shutdown()
            http.join(timeout=3)
    print("PASS: two live OpenCV streams in React; cabin reconnect; evidence; signed report after reload; 390px layout")


if __name__ == "__main__":
    smoke()
