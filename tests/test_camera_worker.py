import os
import threading
import time
import unittest
from unittest.mock import patch

from backend.cameras import CameraHub, parse_source


JPEG = b"\xff\xd8sample\xff\xd9"


def wire(jpeg=JPEG):
    now = time.monotonic_ns()
    return jpeg, now-2_000_000, now, "2026-12-03T12:00:00.000Z", now+1


def wait_until(fn, timeout=2):
    until = time.monotonic() + timeout
    while time.monotonic() < until:
        outcome = fn()
        if outcome:
            return outcome
        time.sleep(.005)
    raise AssertionError("Timed out waiting for camera state")


class FakeWorker:
    def __init__(self, mode):
        self.mode = mode
        self.calls = 0
        self.closed = False

    def read(self, _timeout):
        self.calls += 1
        if self.mode == "one_and_stall" and self.calls == 1:
            return wire()
        if self.mode == "live":
            time.sleep(.010)
            return wire()
        if self.mode == "invalid":
            time.sleep(.010)
            return wire(b"not a jpeg")
        time.sleep(.010)
        return None

    def alive(self):
        return self.mode != "dead"

    def close(self):
        self.closed = True


class CameraTests(unittest.TestCase):
    def test_allowed_sources_only(self):
        for text, value in [("0",0),("off",None),("http://192.168.1.9:8080/video","http://192.168.1.9:8080/video"),
                            ("http://172.16.11.1/a","http://172.16.11.1/a")]:
            self.assertEqual(parse_source(text),value)
        for text in ["-1","./recording.mp4","rtsp://192.168.1.2/a","http://example.com/a","http://8.8.8.8/a",
                     "http://127.0.0.1/video","http://192.168.1.2:0/a","http://user:secret@192.168.1.2/a",
                     "http://192.168.1.2/a\nb","http://192.168.1.2"]:
            with self.subTest(text=text), self.assertRaises(ValueError):
                parse_source(text)

    def test_default_enables_only_driver_and_duplicate_device_rejected(self):
        with patch.dict(os.environ,{},clear=True):
            hub = CameraHub.from_env()
        self.assertEqual(hub.state()["driver"]["status"],"connecting")
        self.assertEqual(hub.state()["cabin"]["status"],"disabled")
        with self.assertRaises(ValueError):
            CameraHub(driver=0,cabin=0)

    def test_concurrent_feeds_and_timestamp_basis(self):
        hub = CameraHub(driver=0,cabin=1,worker_factory=lambda _: FakeWorker("live"))
        frames, locks = {}, threading.Lock()
        def callback(frame):
            # Callback must permit hub API calls (no worker-side native lock).
            self.assertIsNotNone(hub.get_latest(frame.camera))
            with locks:
                frames[frame.camera] = frame
        hub.start(callback)
        self.addCleanup(hub.stop)
        wait_until(lambda: len(frames)==2)
        state = hub.state()
        for camera in ("driver","cabin"):
            self.assertEqual(state[camera]["status"],"connected")
            self.assertEqual(state[camera]["url"],f"/api/cameras/{camera}/frame")
            self.assertEqual(state[camera]["time_basis"],"receipt_only")
            self.assertEqual(state[camera]["receipt_at"],"2026-12-03T12:00:00.000Z")
            self.assertIsNone(state[camera]["capture_at"])
            self.assertIsNone(state[camera]["uncertainty_ms"])
            self.assertEqual(state[camera]["read_ms"],2)
            self.assertEqual(frames[camera].jpeg,JPEG)
        hub.stop()
        self.assertIsNone(hub.get_latest("driver"))
        self.assertIsNone(hub.state()["driver"]["url"])

    def test_stall_restarts_only_the_failed_camera_and_removes_stale_feed(self):
        made = {0:[],1:[]}
        def factory(device):
            mode = "live" if device==1 or made[device] else "one_and_stall"
            worker = FakeWorker(mode)
            made[device].append(worker)
            return worker
        hub = CameraHub(driver=0,cabin=1,worker_factory=factory, stale_s=.04,retry_s=.08,open_timeout_s=.2)
        hub.start()
        self.addCleanup(hub.stop)
        wait_until(lambda: hub.get_latest("driver"))
        wait_until(lambda: hub.state()["driver"]["status"]=="reconnecting")
        self.assertIsNone(hub.get_latest("driver"))
        self.assertEqual(hub.state()["cabin"]["status"],"connected")
        wait_until(lambda: len(made[0])==2 and hub.get_latest("driver"))
        self.assertTrue(made[0][0].closed)
        self.assertEqual(len(made[1]),1)
        self.assertGreater(hub.get_latest("driver").seq,1)

    def test_failed_open_and_bad_frames_retry(self):
        made = []
        def factory(_):
            worker = FakeWorker(["dead","invalid","live"][min(2,len(made))])
            made.append(worker)
            return worker
        hub = CameraHub(worker_factory=factory,retry_s=.01,open_timeout_s=.04)
        hub.start()
        self.addCleanup(hub.stop)
        wait_until(lambda: hub.get_latest("driver"))
        self.assertEqual(len(made),3)
        self.assertTrue(all(worker.closed for worker in made[:2]))

    def test_shutdown_closes_active_blocked_worker_without_respawn(self):
        made = []
        class BlockedWorker:
            def __init__(self):
                self.closed = False
                made.append(self)
            def read(self, _timeout):
                time.sleep(.03)
                return None
            def alive(self):
                return True
            def close(self):
                self.closed = True
        hub = CameraHub(worker_factory=lambda _: BlockedWorker(), open_timeout_s=5, retry_s=.001)
        hub.start()
        wait_until(lambda: len(made) == 1)
        started = time.monotonic()
        hub.stop()
        self.assertLess(time.monotonic() - started, 1.8)
        self.assertTrue(made[0].closed)
        time.sleep(.05)
        self.assertEqual(len(made), 1, "shutdown must not start a replacement worker")


class OpenCVMjpegTests(unittest.TestCase):
    def test_native_workers_acquire_simultaneous_mjpeg_and_reconnect_independently(self):
        """Synthetic HTTP MJPEG camera exercising actual native OpenCV, not hardware."""
        import importlib.util
        from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

        if importlib.util.find_spec("cv2") is None:
            self.skipTest("OpenCV dependency is not installed")
        import cv2
        import numpy as np

        # Distinct real encoded test frame, never used by the dashboard in production.
        image = np.zeros((48, 64, 3), dtype=np.uint8)
        image[:, :, 1] = 240
        ok, encoded = cv2.imencode(".jpg", image)
        self.assertTrue(ok)
        cabin_jpeg = encoded.tobytes()
        image.fill(0)
        image[:, :, 2] = 240
        ok, encoded = cv2.imencode(".jpg", image)
        self.assertTrue(ok)
        driver_jpeg = encoded.tobytes()
        stream_enabled = threading.Event()
        stream_enabled.set()

        class Handler(BaseHTTPRequestHandler):
            def log_message(self, *_):
                pass

            def do_GET(self):
                cabin = self.path == "/cabin"
                jpeg = cabin_jpeg if cabin else driver_jpeg
                if cabin and not stream_enabled.is_set():
                    self.send_error(503)
                    return
                self.send_response(200)
                self.send_header("Content-Type","multipart/x-mixed-replace; boundary=frame")
                self.end_headers()
                try:
                    while stream_enabled.is_set() or not cabin:
                        self.wfile.write(b"--frame\r\nContent-Type: image/jpeg\r\nContent-Length: "
                                         + str(len(jpeg)).encode() + b"\r\n\r\n" + jpeg + b"\r\n")
                        self.wfile.flush()
                        time.sleep(.035)
                except (ConnectionError, OSError):
                    pass

        server = ThreadingHTTPServer(("127.0.0.1",0), Handler)
        server_thread = threading.Thread(target=server.serve_forever,daemon=True)
        server_thread.start()
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        # Loopback-only fixture bypasses the production operator-input parser.
        url = f"http://127.0.0.1:{server.server_port}"
        hub = CameraHub(driver=f"{url}/driver",cabin=f"{url}/cabin",stale_s=.9,retry_s=.1)
        hub.start()
        self.addCleanup(hub.stop)
        first = wait_until(lambda:hub.get_latest("cabin"),timeout=8)
        decoded = cv2.imdecode(np.frombuffer(first.jpeg, dtype=np.uint8), cv2.IMREAD_COLOR)
        self.assertEqual(decoded.shape,(48,64,3))
        self.assertGreater(decoded[:,:,1].mean(),225)
        driver = wait_until(lambda:hub.get_latest("driver"),timeout=8)
        driver_pixels = cv2.imdecode(np.frombuffer(driver.jpeg,dtype=np.uint8), cv2.IMREAD_COLOR)
        self.assertGreater(driver_pixels[:,:,2].mean(),225)
        stream_enabled.clear()
        wait_until(lambda:hub.get_latest("cabin") is None,timeout=5)
        self.assertEqual(hub.state()["cabin"]["status"],"reconnecting")
        self.assertEqual(hub.state()["driver"]["status"],"connected")
        stream_enabled.set()
        again = wait_until(lambda:hub.get_latest("cabin"),timeout=8)
        self.assertGreater(again.seq,first.seq)
