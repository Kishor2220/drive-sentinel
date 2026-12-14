"""Exercise an isolated dual-stream application with changing synthetic JPEGs."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import ctypes
import json
import multiprocessing
import os
from pathlib import Path
import tempfile
import threading
import time

import cv2
import numpy as np
from backend.app import create_app
from tests.examiner_client import TestClient
from tests.test_camera_integration import FixtureHub, make_frame


def rss():
    if os.name != "nt":
        return None
    from ctypes import wintypes
    class Counters(ctypes.Structure):
        _fields_ = [("cb",wintypes.DWORD),("faults",wintypes.DWORD)] + [
            (key,ctypes.c_size_t) for key in ("peak","working","pp","p","pn","n","page","peakpage")]
    info = Counters()
    info.cb = ctypes.sizeof(info)
    current = ctypes.windll.kernel32.GetCurrentProcess
    current.restype = wintypes.HANDLE
    if not ctypes.windll.psapi.GetProcessMemoryInfo(wintypes.HANDLE(current()),
                                                   ctypes.byref(info),info.cb):
        raise ctypes.WinError()
    return info.working


def run(seconds):
    hub = FixtureHub()
    stop = threading.Event()
    counts = {"driver":0, "cabin":0}
    disconnects = dict.fromkeys(counts, 0)
    def camera(name):
        frame = np.zeros((240,320,3), np.uint8)
        while not stop.is_set():
            counts[name] += 1
            seq = counts[name]
            if seq % 45 == 0:
                hub.latest.pop(name, None)
                disconnects[name] += 1
                if stop.wait(.6):
                    break
            frame.fill(25)
            cv2.rectangle(frame,(seq%230,80),(seq%230+70,160),(80,130,170),-1)
            ok, jpeg = cv2.imencode(".jpg",frame)
            assert ok
            item = make_frame(name,seq,jpeg=jpeg.tobytes())
            hub.latest[name] = item
            hub.callback(item)
            stop.wait(.12)

    latencies, samples = [], []
    sessions = linked = 0
    threads_before = threading.active_count()
    with tempfile.TemporaryDirectory() as directory:
        app = create_app(directory, serve_ui=False, camera_hub=hub)
        with TestClient(app) as c, ThreadPoolExecutor(4) as pool:
            def request(verb, path, **kwargs):
                t = time.monotonic()
                response = c.request(verb,path,**kwargs)
                latencies.append(time.monotonic()-t)
                response.raise_for_status()
                return response.json()
            start, cpu = time.monotonic(), time.process_time()
            workers = [pool.submit(camera,k) for k in counts]
            try:
                while time.monotonic()-start < seconds:
                    sid = request("POST","/api/session/start")["session"]["id"]
                    with c.websocket_connect("/ws") as ws:
                        assert ws.receive_json()["session"]["id"] == sid
                    for pedal in ("brake","clutch"):
                        request("POST","/api/pedal",json={"pedal":pedal,"pressed":True})
                    time.sleep(.5)
                    with app.state.evidence.lock:
                        buffered = sum(len(q) for q in app.state.evidence.frames.values())
                        pending = len(app.state.evidence.pending)
                    for action in ("pause","resume","end"):
                        request("POST","/api/session/"+action)
                    reports = [pool.submit(request,"GET","/api/report/"+sid) for _ in range(2)]
                    report = reports[0].result()
                    assert reports[1].result()["integrity"]["valid"] and report["integrity"]["signature_valid"]
                    linked += sum(bool(link.get("url")) for event in report["events"] for link in event.get("evidence",[]))
                    sessions += 1
                    samples.append((rss(),threading.active_count(),len(multiprocessing.active_children()),
                                    buffered,pending))
            finally:
                stop.set()
                for future in workers:
                    future.result(15)
            duration = time.monotonic()-start
            cpu_percent = (time.process_time()-cpu)*100/duration
            storage = sum(p.stat().st_size for p in Path(directory).glob("sessions.sqlite3*"))
        assert app.state.flush_task.done() and not app.state.websocket_listeners and linked > 0
    memory = [s[0] for s in samples if s[0] is not None]
    return dict(seconds=round(duration,2), cpu_percent_one_core=round(cpu_percent,2),
                rss_first_peak_last=([memory[0],max(memory),memory[-1]] if memory else None),
                frames=counts, fps={k:round(v/duration,2) for k,v in counts.items()}, disconnects=disconnects,
                sessions=sessions,linked_images=linked,db_and_wal_bytes=storage,
                python_threads_before_peak_after=[threads_before,max(s[1] for s in samples),threading.active_count()],
                child_process_peak=max(s[2] for s in samples),queue_end_samples_max=[max(s[i] for s in samples) for i in (3,4)],
                requests=len(latencies),p95_ms=round(float(np.percentile(latencies,95))*1000,2))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--seconds",type=int,default=300)
    args = parser.parse_args()
    if args.seconds < 1:
        parser.error("Duration must be positive")
    print(json.dumps(run(args.seconds),indent=2))
