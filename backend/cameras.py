"""Two independent OpenCV camera workers with an isolated native I/O watchdog."""
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
import ipaddress
import logging
import multiprocessing as mp
import os
import re
import sys
import threading
import time
from typing import Callable
from urllib.parse import urlsplit
from http.client import HTTPConnection
import numpy as np


LOG = logging.getLogger(__name__)
CAMERAS = ("driver", "cabin")
LAN = tuple(ipaddress.ip_network(net) for net in ("10.0.0.0/8", "172.16.0.0/12", "192.168.0.0/16"))
MAX_JPEG = 512 * 1024
MAX_WIDTH = 960
MAX_HEIGHT = 720
MAX_FPS = 12
NANO_PER_MS = 1_000_000


def parse_source(value: str) -> int | str | None:
    """OpenCV accepts filenames and many protocols; deliberately expose neither."""
    v = value.strip()
    if v.casefold() in {"", "off"}:
        return None
    if re.fullmatch(r"[0-9]{1,2}", v):
        return int(v)
    if any(ord(c) <= 32 for c in v) or "\\" in v:
        raise ValueError("Use a webcam index, off, or a private-LAN HTTP MJPEG URL.")
    try:
        u = urlsplit(v)
        ip = ipaddress.IPv4Address(u.hostname or "")
        port = u.port
        if (u.scheme != "http" or u.username is not None or u.password is not None or
                u.fragment or not u.path.startswith("/") or not any(ip in net for net in LAN) or
                (port is not None and port == 0)):
            raise ValueError
    except ValueError as exc:
        raise ValueError("Use a webcam index, off, or a private-LAN HTTP MJPEG URL without credentials.") from exc
    return v


def _utc_now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="milliseconds").replace("+00:00", "Z")


@dataclass(frozen=True)
class Frame:
    camera: str
    seq: int
    jpeg: bytes
    received_ns: int
    received_at: str
    read_ms: float
    read_started_ns: int
    published_ns: int

    @property
    def capture_at(self) -> None:
        return None

    @property
    def uncertainty_ms(self) -> None:
        return None

    @property
    def time_basis(self) -> str:
        return "receipt_only"


# Internal process message: JPEG, start of read, receipt monotonic, UTC receipt, JPEG available.
WireFrame = tuple[bytes, int, int, str, int]


class _MjpegCapture:
    """Read only JPEG bytes from the configured HTTP connection."""
    def __init__(self, cv, source):
        endpoint = urlsplit(source)
        self.cv = cv
        self.connection = HTTPConnection(endpoint.hostname, endpoint.port, timeout=4)
        self.buffer = bytearray()
        try:
            self.connection.request("GET", endpoint.path + ("?" + endpoint.query if endpoint.query else ""))
            self.response = self.connection.getresponse()
        except Exception:
            self.connection.close()
            raise

    def isOpened(self):
        return self.response.status == 200 and self.response.getheader("Content-Type", "").lower().startswith("multipart/x-mixed-replace")

    def read(self):
        while len(self.buffer) <= MAX_JPEG + 8192:
            start = self.buffer.find(bytes.fromhex("ffd8"))
            end = self.buffer.find(bytes.fromhex("ffd9"), start + 2) if start >= 0 else -1
            if end >= 0:
                packet = bytes(self.buffer[start:end + 2])
                del self.buffer[:end + 2]
                from io import BytesIO
                from PIL import Image
                with Image.open(BytesIO(packet), formats=("JPEG",)) as header:
                    if header.width * header.height > 12_000_000:
                        return False, None
                frame = self.cv.imdecode(np.frombuffer(packet, np.uint8), self.cv.IMREAD_COLOR)
                return frame is not None, frame
            block = self.response.read1(8192)
            if not block:
                break
            self.buffer.extend(block)
        return False, None

    def release(self):
        self.response.close()
        self.connection.close()


def _open_capture(cv, source: int | str, prefer_dshow: bool = True):
    if isinstance(source, str):
        return _MjpegCapture(cv, source)
    if sys.platform == "win32" and prefer_dshow:
        # CAP_ANY on Windows can pick Media Foundation. If DSHOW cannot
        # open this device, try that default without locking the first handle.
        capture = cv.VideoCapture(source, cv.CAP_DSHOW)
        if not capture.isOpened():
            capture.release()
            capture = cv.VideoCapture(source)
    else:
        capture = cv.VideoCapture(source)
    if capture.isOpened():
        capture.set(cv.CAP_PROP_FRAME_WIDTH, 640)
        capture.set(cv.CAP_PROP_FRAME_HEIGHT, 480)
        # Advisory; not all camera drivers respect this.
        capture.set(cv.CAP_PROP_BUFFERSIZE, 1)
    return capture


def _opencv_process(source: int | str, output, stop, prefer_dshow: bool) -> None:
    import cv2 as cv

    # A child receives Ctrl+C too on Windows consoles.  It must only use the
    # event supplied by its owner; otherwise KeyboardInterrupt can interrupt
    # native read/encode calls and make the parent watchdog mistake shutdown
    # for a camera failure.
    try:
        capture = _open_capture(cv, source, prefer_dshow)
    except (KeyboardInterrupt, SystemExit):
        return
    try:
        if not capture.isOpened():
            return
        next_jpeg = 0
        while not stop.is_set():
            started = time.monotonic_ns()
            ok, image = capture.read()
            received = time.monotonic_ns()
            received_at = _utc_now()
            if not ok or image is None or image.size == 0:
                return
            if received < next_jpeg:
                # Continue draining queued camera data instead of sleeping
                # with an old frame stuck in an FFmpeg/driver buffer.
                if isinstance(source, int):
                    stop.wait(.005)
                continue
            next_jpeg = received + 1_000_000_000 // MAX_FPS
            h, w = image.shape[:2]
            scale = min(1, MAX_WIDTH / w, MAX_HEIGHT / h)
            if scale < 1:
                image = cv.resize(image, (max(1, int(w * scale)), max(1, int(h * scale))), interpolation=cv.INTER_AREA)
            ok, data = cv.imencode(".jpg", image, [cv.IMWRITE_JPEG_QUALITY, 72])
            if not ok:
                continue
            jpeg = data.tobytes()
            if len(jpeg) > MAX_JPEG:
                continue
            output.send((jpeg, started, received, received_at, time.monotonic_ns()))
    except (KeyboardInterrupt, SystemExit):
        # The parent will set stop and reap us.  Do not emit a traceback from
        # OpenCV's native boundary during console shutdown.
        pass
    finally:
        try:
            capture.release()
        except Exception:
            pass
        output.close()


class _NativeWorker:
    def __init__(self, source: int | str, *, prefer_dshow: bool = True):
        # Spawn is portable and avoids forking an active FastAPI worker thread.
        ctx = mp.get_context("spawn")
        # One-way pipe gives bounded backpressure, with no background queue
        # and EOF on a worker crash. The parent discards its write end.
        self.output, send = ctx.Pipe(duplex=False)
        self._close_lock = threading.Lock()
        self._closed = False
        self.done = ctx.Event()
        self.process = ctx.Process(target=_opencv_process, args=(source, send, self.done, prefer_dshow), daemon=True)
        try:
            self.process.start()
        except BaseException:
            self.output.close()
            self.process.close()
            raise
        finally:
            send.close()

    def read(self, timeout: float) -> WireFrame | None:
        if not self.output.poll(timeout):
            return None
        try:
            return self.output.recv()
        except EOFError:
            return None

    def alive(self) -> bool:
        return self.process.is_alive()

    def close(self, timeout: float = .75) -> None:
        with self._close_lock:
            if self._closed:
                return
            self._close(timeout)
            self._closed = True

    def _close(self, timeout):
        self.done.set()
        self.process.join(min(.30, timeout))
        if self.process.is_alive():
            self.process.terminate()
            self.process.join(min(.50, timeout))
        if self.process.is_alive():
            self.process.kill()
            self.process.join(.25)
        self.output.close()
        if not self.process.is_alive():
            self.process.close()


class _Slot:
    def __init__(self, camera: str, source: int | str | None):
        self.camera, self.source = camera, source
        self.seq = 0
        self.latest: Frame | None = None
        self.status = "disabled" if source is None else "connecting"


class CameraHub:
    def __init__(self, driver: int | str | None = 0, cabin: int | str | None = None, *,
                 worker_factory: Callable = _NativeWorker, open_timeout_s: float = 8,
                 stale_s: float = 3.5, retry_s: float = 1.0):
        if driver is not None and driver == cabin:
            raise ValueError("Driver and cabin sources must be different.")
        self._slots = {"driver": _Slot("driver", driver), "cabin": _Slot("cabin", cabin)}
        self._worker_factory = worker_factory
        self._open_timeout_s, self._stale_s, self._retry_s = open_timeout_s, stale_s, retry_s
        self._stop = threading.Event()
        self._threads: list[threading.Thread] = []
        self._workers: dict[str, object] = {}
        self._lock = threading.RLock()
        self._on_frame: Callable[[Frame], None] | None = None

    @classmethod
    def from_env(cls) -> "CameraHub":
        return cls(parse_source(os.environ.get("DRIVER_CAMERA", "0")),
                   parse_source(os.environ.get("CABIN_CAMERA", "off")))

    def start(self, on_frame: Callable[[Frame], None] | None = None) -> None:
        with self._lock:
            if any(t.is_alive() for t in self._threads):
                return
            self._on_frame = on_frame
            self._stop.clear()
            self._threads = []
            for slot in self._slots.values():
                if slot.source is not None:
                    slot.status = "connecting"
                    thread = threading.Thread(target=self._monitor, args=(slot,), name=f"camera-{slot.camera}", daemon=True)
                    thread.start()
                    self._threads.append(thread)

    def stop(self) -> None:
        """Stop retries first, then actively unblock native capture workers."""
        self._stop.set()
        # Do not wait for a monitor to finish a potentially blocked read: the
        # process boundary is specifically what lets us bound this operation.
        with self._lock:
            active = tuple(self._workers.values())
        for worker in active:
            try:
                worker.close()
            except Exception:
                LOG.debug("Camera worker cleanup failed during shutdown", exc_info=True)
        for thread in self._threads:
            if thread is not threading.current_thread():
                thread.join(1.5)
        with self._lock:
            for slot in self._slots.values():
                slot.latest = None
                slot.status = "disabled" if slot.source is None else "disconnected"

    def reconfigure(self, driver: int | str | None, cabin: int | str | None) -> None:
        """Safely replace local camera sources and restart bounded workers."""
        if driver is not None and driver == cabin:
            raise ValueError("Driver and cabin sources must be different.")
        callback = self._on_frame
        self.stop()
        with self._lock:
            self._slots = {"driver": _Slot("driver", driver), "cabin": _Slot("cabin", cabin)}
        self.start(callback)

    def _monitor(self, slot: _Slot) -> None:
        attempt = 0
        while not self._stop.is_set():
            worker = None
            try:
                if self._stop.is_set():
                    break
                # DSHOW occasionally opens successfully but stalls on its
                # first read. Reconnect with the default backend on alternate
                # attempts so that that native driver cannot trap us forever.
                if self._worker_factory is _NativeWorker:
                    worker = _NativeWorker(slot.source, prefer_dshow=attempt % 2 == 0)
                else:
                    worker = self._worker_factory(slot.source)
                with self._lock:
                    if self._stop.is_set():
                        worker.close()
                        break
                    self._workers[slot.camera] = worker
                deadline = time.monotonic() + self._open_timeout_s
                while not self._stop.is_set() and time.monotonic() < deadline:
                    item = worker.read(.15)
                    if item is None:
                        if not worker.alive():
                            break
                        continue
                    jpeg, started, received, received_at, published = item
                    if (not 4 <= len(jpeg) <= MAX_JPEG or not jpeg.startswith(b"\xff\xd8") or
                            not jpeg.endswith(b"\xff\xd9") or not started <= received <= published):
                        continue
                    if self._stop.is_set() or (time.monotonic_ns() - received) / 1e9 > self._stale_s:
                        continue
                    deadline = time.monotonic() + self._stale_s
                    with self._lock:
                        slot.seq += 1
                        frame = Frame(slot.camera, slot.seq, jpeg, received, received_at,
                                      (received - started) / NANO_PER_MS, started, published)
                        slot.latest = frame
                        slot.status = "connected"
                    if self._on_frame is not None:
                        try:
                            self._on_frame(frame)
                        except Exception:
                            LOG.exception("Camera frame callback failed: %s", slot.camera)
            except Exception:
                # Avoid echoing source credentials or LAN paths in console/logs.
                if not self._stop.is_set():
                    LOG.warning("Camera worker stopped: %s", slot.camera)
            finally:
                with self._lock:
                    if self._workers.get(slot.camera) is worker:
                        self._workers.pop(slot.camera, None)
                with self._lock:
                    slot.latest = None
                    slot.status = "disconnected" if self._stop.is_set() else "reconnecting"
                if worker is not None:
                    try:
                        worker.close()
                    except Exception:
                        LOG.warning("Camera worker cleanup failed: %s", slot.camera)
            attempt += 1
            if self._stop.is_set():
                break
            self._stop.wait(self._retry_s)

    def get_latest(self, camera: str) -> Frame | None:
        with self._lock:
            slot = self._slots.get(camera)
            frame = slot.latest if slot else None
            if frame and (time.monotonic_ns() - frame.received_ns) / 1e9 <= self._stale_s:
                return frame
            return None

    def state(self) -> dict:
        with self._lock:
            out = {}
            for key, slot in self._slots.items():
                frame = self.get_latest(key)
                fallback = "reconnecting" if slot.status == "connected" else slot.status
                out[key] = {"status": "connected" if frame else fallback, "url":f"/api/cameras/{key}/frame" if frame else None,
                            "time_basis": "receipt_only" if frame else None, "capture_at": None,
                            "uncertainty_ms": None, "receipt_at":frame.received_at if frame else None,
                            "read_ms":round(frame.read_ms, 2) if frame else None,
                            "encode_ms":round((frame.published_ns-frame.received_ns)/NANO_PER_MS, 2) if frame else None,
                            "seq":frame.seq if frame else None}
            return out
