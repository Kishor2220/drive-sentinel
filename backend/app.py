import asyncio
import sqlite3
import os
import threading
import time

from contextlib import asynccontextmanager, suppress
from datetime import datetime
from pathlib import Path
from typing import Literal

from fastapi import FastAPI, HTTPException, Request, WebSocket, WebSocketDisconnect
from fastapi.responses import Response
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, StrictBool
from starlette.middleware.trustedhost import TrustedHostMiddleware

from . import monitoring_zones
from .local_access import LocalAccess
from fastapi.exceptions import RequestValidationError
from .frame_guard import FrameGuard
from . import lighting
from .readiness import inspect as inspect_readiness, matching_key
from .cameras import CameraHub
from .cameras import parse_source
from .evidence import Evidence
from .identity import ContinuousIdentity, IdentityError, OpenCVIdentity
from .landmarks import LandmarkError, MediaPipeTasks
from .liveness import LivenessChallenge
from .presentation import PresentationAttackDetector, load_configuration
from .verification import UnifiedVerification
from .driver_zone import DriverFaceTracker
from .intervention import ZoneMonitor
from .cabin_pose import associate
from .pedals import PedalAdapter
from .postgres_sync import PostgresSync, SyncRejected, SyncUnavailable
from .store import Conflict, Store
from .reports import pdf_report

LOCAL_ORIGINS = {f"http://{host}:{port}" for host in ("localhost","127.0.0.1") for port in (8000,5173,4173)}


class Pedal(BaseModel):
    pedal: Literal["brake", "clutch"]
    pressed: StrictBool


class CandidateEnrollment(BaseModel):
    display_name: str
    consent: StrictBool
    image_base64: str


class CandidateProbe(BaseModel):
    image_base64: str

class ZoneConfiguration(BaseModel):
    driver: list[float]
    cabin: dict[str, list[float]]


class CameraConfiguration(BaseModel):
    driver: str = "off"
    cabin: str = "off"


def create_app(root=None, serve_ui=True, camera_hub=None, calibration=None, identity_engine=None, presentation_detector=None):
    folder = Path(root or os.environ.get("DRIVE_SENTINEL_DATA", ".runtime"))
    listeners = set()

    @asynccontextmanager
    async def lifespan(app):
        app.state.store = Store(folder)
        cameras = None
        task = None
        try:
            cameras = camera_hub if camera_hub is not None else (
                CameraHub.from_env() if serve_ui else CameraHub(None,None))
            app.state.cameras = cameras
            evidence = Evidence(app.state.store, calibration=calibration)
            app.state.evidence = evidence
            app.state.identity_engine = identity_engine or OpenCVIdentity()
            app.state.identity_monitor = ContinuousIdentity(app.state.store, app.state.identity_engine)
            app.state.presentation_config_path = folder / "presentation_attack.json"
            app.state.presentation = presentation_detector or PresentationAttackDetector(load_configuration(app.state.presentation_config_path))
            app.state.presentation_config_path.write_text(__import__("json").dumps(app.state.presentation.configuration, indent=2), encoding="utf-8")
            app.state.presentation_status = app.state.presentation.availability() | {"advisory":True, "temporal_samples":0}
            app.state.verification = UnifiedVerification()
            app.state.driver_tracker = DriverFaceTracker()
            app.state.camera_security_lock = threading.RLock()
            app.state.driver_face_status = {"state":"face_absent", "advisory":True}
            app.state.landmarks = MediaPipeTasks()
            app.state.liveness = LivenessChallenge()
            app.state.liveness_status = app.state.liveness.tick(camera_available=False)
            app.state.liveness_terminal_audit = None
            event_loop = asyncio.get_running_loop()
            app.state.event_loop = event_loop
            def update_liveness(status):
                previous = app.state.liveness_status
                app.state.liveness_status = status
                key = (app.state.liveness.challenge_id, status.get("state"))
                if status.get("state") in {"completed", "timed_out"} and key != app.state.liveness_terminal_audit:
                    app.state.store.record_liveness(status)
                    app.state.liveness_terminal_audit = key
                if status != previous:
                    changed()
                return status
            app.state.update_liveness = update_liveness
            zones = monitoring_zones.load(folder, app.state.driver_tracker.roi)
            app.state.driver_tracker.roi = zones["driver"]
            app.state.intervention = ZoneMonitor(zones["cabin"])
            app.state.zones_confirmed = False
            app.state.cabin_seen = False
            app.state.hand_overlay = None
            app.state.intervention_status = {"state":"not_configured", "advisory":True}
            app.state.intervention_audit_key = None
            app.state.last_pedal_state = None
            app.state.pedal_adapter = PedalAdapter(lambda pedal, pressed, source, now: setattr(app.state, "last_pedal_state", evidence.pedal(pedal, pressed, source, now)))
            app.state.observation_boundary_ns = time.monotonic_ns()
            app.state.source_lock = asyncio.Lock()
            app.state.frame_guard = FrameGuard()
            app.state.lighting = {key: lighting.unavailable() for key in ("driver", "cabin")}
            app.state.storage_error = False
            def update_lighting(camera, quality, frame=None, scope="frame"):
                previous = app.state.lighting[camera]
                app.state.lighting[camera] = quality | {"scope":scope, "frame_seq":frame.seq if frame else None}
                if (previous.get("state"), previous.get("scope")) != (quality["state"], scope):
                    changed()

            def reject_observation(camera, detail, state="image_quality_unavailable"):
                if camera == "driver":
                    if (app.state.driver_face_status.get("state") == state
                            and app.state.identity_monitor.status.get("state") == state
                            and app.state.identity_monitor.status.get("detail") == detail
                            and app.state.presentation_status.get("state") == "unavailable"
                            and app.state.liveness.state == "not_started"):
                        return
                    app.state.driver_tracker.reset()
                    app.state.driver_face_status = {"state":state, "advisory":True}
                    app.state.identity_monitor.reset(state, detail=detail)
                    app.state.presentation_status = app.state.presentation.unavailable(detail)
                    update_liveness(app.state.liveness.invalidate(detail))
                    app.state.verification.reset(detail)
                else:
                    if (app.state.intervention_status.get("state") == state
                            and app.state.intervention_status.get("detail") == detail
                            and app.state.hand_overlay is None):
                        return
                    app.state.intervention.reset()
                    app.state.hand_overlay = None
                    app.state.intervention_status = {"state":state, "detail":detail, "advisory":True,
                                                     "detected_hands":None, "pose_status":"unavailable"}
                    key = (state, None, None, None, None, "unavailable")
                    if key != app.state.intervention_audit_key:
                        evidence.cabin(app.state.intervention_status)
                        app.state.intervention_audit_key = key
                changed()

            def on_frame(frame):
                stamp = frame.received_ns
                if stamp < app.state.observation_boundary_ns:
                    return
                exposure = app.state.frame_guard.accept(frame, time.monotonic_ns())
                evidence.record(frame)  # The original JPEG is always retained, even in poor light.
                # An accepted frame establishes a stream even when it is too
                # dark for inference. A disconnect must still close its replay.
                if frame.camera == "cabin":
                    app.state.cabin_seen = True
                quality = lighting.assess(exposure)
                if not quality["usable"]:
                    update_lighting(frame.camera, quality, frame)
                    reject_observation(frame.camera, quality["detail"])
                    return
                if frame.camera == "cabin":
                    update_lighting("cabin", quality, frame)
                if frame.camera == "driver":
                    with app.state.camera_security_lock:
                        inspection = None
                        try:
                            if hasattr(app.state.identity_engine, "inspect_jpeg"):
                                inspection = app.state.identity_engine.inspect_jpeg(frame.jpeg)
                                app.state.driver_face_status = app.state.driver_tracker.update(
                                    [list(map(float, face[:4])) for face in inspection["faces"]], inspection["width"], inspection["height"])
                            else:
                                app.state.driver_face_status = {"state":"driver_face", "track_id":"test-adapter", "advisory":True}
                            app.state.driver_face_status.update(frame_seq=frame.seq, receipt_at=frame.received_at)
                            box = app.state.driver_face_status.get("box")
                            if box:
                                face_quality = lighting.assess(exposure, box)
                                # A warning on either the frame or detected face is useful;
                                # a severely clipped face cannot produce a positive assertion.
                                if not face_quality["usable"] or face_quality["state"] != "no_extreme_exposure":
                                    quality = face_quality
                                    scope = "face"
                                else:
                                    scope = "frame"
                                update_lighting("driver", quality, frame, scope)
                                if not quality["usable"]:
                                    reject_observation("driver", quality["detail"])
                                    return
                            else:
                                update_lighting("driver", quality, frame)
                            if app.state.driver_face_status["state"] != "driver_face":
                                identity_status = app.state.identity_monitor.reset(app.state.driver_face_status["state"], detail="Driver face assignment is ambiguous or unavailable.")
                                app.state.presentation_status = app.state.presentation.unavailable("Driver face assignment is ambiguous or unavailable.")
                            else:
                                previous_track = app.state.identity_monitor.status.get("track_id")
                                if previous_track and previous_track != app.state.driver_face_status.get("track_id"):
                                    identity_status = app.state.identity_monitor.reset("driver_face_changed", detail="A different driver face was tracked.")
                                    app.state.presentation.reset()
                                    update_liveness(app.state.liveness.invalidate("Tracked driver face changed."))
                                active = app.state.store.current()
                                session_id = active["id"] if active and active["status"] == "running" else None
                                identity_status = app.state.identity_monitor.observe_frame(frame, inspection, app.state.driver_face_status.get("track_id"), session_id,
                                    force=app.state.liveness.state in {"preparing","awaiting_response"})
                                app.state.presentation_status = app.state.presentation.observe(frame.jpeg, app.state.driver_face_status.get("box_pixels"),
                                    candidate_id=app.state.identity_monitor.candidate_id, session_id=active["id"] if active and active["status"] == "running" else None,
                                    track_id=app.state.driver_face_status.get("track_id"))
                                if "observed_at" in app.state.presentation_status:
                                    app.state.presentation_status["observed_at"] = min(stamp / 1e9, app.state.presentation_status["observed_at"])
                        except IdentityError as exc:
                            update_lighting("driver", quality, frame)
                            identity_status = app.state.identity_monitor.reset("uncertain", detail=str(exc))
                            app.state.presentation_status = app.state.presentation.unavailable(str(exc))
                    # A completed action belongs to the face that completed it;
                    # any mismatch/uncertainty after that point discards it.
                    if identity_status and identity_status.get("state") != "matched":
                        update_liveness(app.state.liveness.invalidate("Driver identity or face continuity changed."))
                    if app.state.presentation_status.get("state") in {"suspected_spoof", "unavailable"}:
                        update_liveness(app.state.liveness.invalidate("Presentation-attack evidence is unavailable or suspicious."))
                if frame.camera == "driver" and app.state.liveness.state in {"preparing", "awaiting_response"}:
                    try:
                        result = app.state.landmarks.face(frame.jpeg, frame.received_ns // 1_000_000)
                        points = result.face_landmarks[0] if len(result.face_landmarks) == 1 and app.state.driver_face_status.get("state") == "driver_face" else None
                        box = app.state.driver_face_status.get("box")
                        if not box or not points or len(points) <= 386 or not all(
                            box[0] <= points[i].x <= box[0]+box[2] and box[1] <= points[i].y <= box[1]+box[3]
                            for i in (1, 33, 263)
                        ):
                            update_liveness(app.state.liveness.invalidate("Landmarks lost driver association."))
                            return
                        update_liveness(app.state.liveness.observe(points,
                                                                     camera_available=True))
                    except LandmarkError as exc:
                        update_liveness(app.state.liveness.unavailable(str(exc)))
                if frame.camera == "cabin":
                    try:
                        result = app.state.landmarks.hands(frame.jpeg, frame.received_ns // 1_000_000)
                        roles = None
                        pose_status = "not_configured"
                        if app.state.landmarks.pose_path and app.state.landmarks.driver_side in {"left", "right"}:
                            try:
                                poses = app.state.landmarks.cabin_poses(frame.jpeg, frame.received_ns // 1_000_000)
                                roles = associate(result.hand_landmarks, poses, app.state.landmarks.driver_side)
                                pose_status = "observed" if any(role != "uncertain" for role in roles) else "uncertain"
                            except Exception:
                                # Optional pose failure must not stop hand counting or
                                # retain a previous seat association.
                                pose_status = "unavailable"
                        app.state.intervention_status = app.state.intervention.observe(
                            result.hand_landmarks, frame.received_ns // 1_000_000, roles)
                        app.state.intervention_status["pose_status"] = pose_status
                        app.state.hand_overlay = {"frame_seq":frame.seq, "receipt_at":frame.received_at,
                                                  "points":[[p.x, p.y] for hand in result.hand_landmarks for p in hand],
                                                  "tracks":app.state.intervention_status.get("tracks", [])} if app.state.intervention_status["state"] != "uncertain" else None
                        audit_key = (app.state.intervention_status.get("state"), app.state.intervention_status.get("zone"),
                                     app.state.intervention_status.get("detected_hands"), app.state.intervention_status.get("extra_hands"),
                                     app.state.intervention_status.get("instructor_zone"),
                                     app.state.intervention_status.get("reason"),
                                     tuple(app.state.intervention_status.get("instructor_zones", [])),
                                     tuple(app.state.intervention_status.get("review_zones", [])),
                                     app.state.intervention_status.get("pose_status"))
                        different = audit_key != app.state.intervention_audit_key
                        if evidence.cabin(app.state.intervention_status, frame, different) or different:
                            app.state.intervention_audit_key = audit_key
                            changed()
                    except LandmarkError as exc:
                        reject_observation("cabin", str(exc), state="unavailable")

            def guarded_frame(frame):
                with app.state.camera_security_lock:
                    try:
                        on_frame(frame)
                    except sqlite3.DatabaseError:
                        app.state.storage_error = True
                        app.state.hand_overlay = None
                        app.state.intervention.reset()
                        app.state.intervention_audit_key = None
                        app.state.intervention_status = {"state":"unavailable", "advisory":True,
                                                         "detail":"Evidence storage unavailable."}
                        changed()
                    except Exception:
                        detail = "Camera observation unavailable or inference failed."
                        update_lighting(frame.camera, lighting.unavailable(detail))
                        reject_observation(frame.camera, detail, state="unavailable")
            cameras.start(guarded_frame)

            async def flush_loop():
                retry_delay = 1
                while True:
                    await asyncio.sleep(.10)
                    with app.state.camera_security_lock:
                        update_liveness(app.state.liveness.tick(camera_available=cameras.get_latest("driver") is not None))
                        app.state.verification.tick()
                    try:
                        with app.state.camera_security_lock:
                            if app.state.cabin_seen and cameras.get_latest("cabin") is None:
                                app.state.intervention.reset()
                                app.state.intervention_audit_key = None
                                app.state.hand_overlay = None
                                evidence.disconnect()
                                app.state.cabin_seen = False
                                changed()
                        flushed = evidence.flush()
                    except (OSError, sqlite3.DatabaseError):
                        app.state.storage_error = True
                        await asyncio.sleep(retry_delay)
                        retry_delay = min(30, retry_delay * 2)
                        continue
                    retry_delay = 1
                    if flushed:
                        app.state.storage_error = False
                        changed()

            task = asyncio.create_task(flush_loop())
            app.state.flush_task = task
            yield
        finally:
            if task:
                task.cancel()
                with suppress(asyncio.CancelledError):
                    await task
            if cameras:
                await asyncio.to_thread(cameras.stop)
            if hasattr(app.state, 'landmarks'):
                app.state.landmarks.close()
            app.state.store.db.close()

    app = FastAPI(title="Drive Sentinel", version="0.2.0", lifespan=lifespan)
    app.state.websocket_listeners = listeners

    @app.exception_handler(sqlite3.DatabaseError)
    @app.exception_handler(OSError)
    async def storage_failure(request, error):
        app.state.storage_error = True
        return JSONResponse({"detail":"Local I/O failed. Check disk space, runtime permissions and database health."},status_code=503)

    @app.exception_handler(RequestValidationError)
    async def invalid_request(request, error):
        return JSONResponse({"detail":"Invalid request fields."}, status_code=422)
    app.add_middleware(TrustedHostMiddleware, allowed_hosts=["localhost", "127.0.0.1"] if serve_ui else ["localhost", "127.0.0.1", "testserver"])

    @app.middleware("http")
    async def local_mutations(request: Request, call_next):
        origin = request.headers.get("origin")
        if request.method in {"POST","PUT","DELETE","PATCH"} and origin and origin not in LOCAL_ORIGINS and origin != "http://" + request.headers.get("host", ""):
            return JSONResponse({"detail":"Local console origin required."}, status_code=403)
        if request.method in {"POST", "PUT", "PATCH"}:
            body = bytearray()
            async for chunk in request.stream():
                if len(body) + len(chunk) > 7_000_000:
                    return JSONResponse({"detail":"Request too large."}, status_code=413)
                body.extend(chunk)
            request._body = bytes(body)
        response = await call_next(request)
        if request.url.path.startswith("/api/"):
            response.headers["Cache-Control"] = "no-store"
        return response

    def changed():
        def wake():
            for listener in tuple(listeners):
                listener.set()
        app.state.event_loop.call_soon_threadsafe(wake)

    def snapshot(base=None):
        with app.state.camera_security_lock:
            state = base if base is not None else app.state.store.state()
            state["cameras"] = app.state.evidence.view_cameras(app.state.cameras)
            # A missing or stale frame cannot carry a prior positive assertion.
            if app.state.cameras.get_latest("driver") is None:
                app.state.lighting["driver"] = lighting.unavailable()
                app.state.identity_monitor.driver_unavailable()
                app.state.driver_tracker.reset()
                app.state.driver_face_status = {"state":"camera_unavailable", "advisory":True}
                app.state.presentation_status = app.state.presentation.unavailable("No fresh driver-camera frame is available.")
                if app.state.liveness.state == "completed":
                    app.state.liveness_status = app.state.liveness.invalidate("Driver camera disconnected.")
            if app.state.cameras.get_latest("cabin") is None:
                app.state.lighting["cabin"] = lighting.unavailable()
                app.state.intervention.reset()

                status = "not_configured" if state["cameras"]["cabin"]["status"] == "disabled" else "unavailable"
                app.state.intervention_status = {"state":status, "advisory":True}
                app.state.intervention_audit_key = None
            state["lighting"] = dict(app.state.lighting)
            state["snapshot_monotonic"] = time.monotonic()
            state["identity"] = app.state.identity_monitor.status
            state["liveness"] = app.state.liveness_status
            active = app.state.store.current()
            session_id = active["id"] if active and active["status"] == "running" else None
            state["presentation_attack"] = app.state.presentation_status
            state["driver_face"] = app.state.driver_face_status
            state["verification"] = app.state.verification.update(identity=state["identity"], liveness=state["liveness"],
                                                                    pad=state["presentation_attack"], session_id=session_id,
                                                                    track_id=state["driver_face"].get("track_id"))
            if state["verification"]["fully_verified"] and (app.state.storage_error or
                    not matching_key(folder/"checkpoint-key.pem", app.state.store)):
                state["verification"] = app.state.verification.reset("Audit storage or signing key unavailable.")
            state["monitoring_zones"] = {"driver":app.state.driver_tracker.roi, "cabin":app.state.intervention.zones}
            state["hand_overlay"] = app.state.hand_overlay if app.state.intervention_status["state"] in {"clear", "observing", "review_required", "suspected_intrusion"} else None
            state["intervention"] = app.state.intervention_status
            state["cameras"]["cabin"]["intervention_status"] = app.state.intervention_status["state"]
            return state

    @app.get("/api/state")
    async def state():
        return snapshot()

    @app.get("/api/candidates")
    async def candidates():
        return {"candidates": app.state.store.candidates()}

    @app.get("/api/history")
    async def history(query: str = "", status: str = ""):
        if status and status not in {"running", "paused", "ended"}: raise HTTPException(422, "Unknown session status filter.")
        return {"sessions": app.state.store.history(query, status)}

    @app.get("/api/readiness")
    async def readiness():
        return await asyncio.to_thread(inspect_readiness, app.state, folder, bool(listeners))

    @app.get("/api/health")
    async def health():
        db_path = folder / "sessions.sqlite3"
        return {"status":"ok", "advisory":True, "websocket_clients":len(listeners), "cameras":app.state.cameras.state(),
                "models":{"face":app.state.landmarks.face_model.is_file(), "hand":app.state.landmarks.hand_model.is_file(),
                          "presentation_attack":app.state.presentation.availability()},
                "database":{"available":db_path.exists(), "bytes":db_path.stat().st_size if db_path.exists() else 0},
                "storage":{"runtime_bytes":sum(path.stat().st_size for path in folder.glob("*") if path.is_file())},
                "synchronization":{"configured":bool(os.environ.get("DRIVE_SENTINEL_POSTGRES_DSN")), "driver_available":__import__("importlib").util.find_spec("psycopg") is not None}}

    @app.post("/api/cameras/zones")
    async def configure_zones(body: ZoneConfiguration):
        with app.state.camera_security_lock:
            active = app.state.store.current()
            if active and active["status"] == "running":
                raise HTTPException(409, "Pause or end the session before changing zones.")
            try:
                config = monitoring_zones.validate(body.driver, body.cabin)
            except ValueError as exc:
                raise HTTPException(422, str(exc)) from exc
            monitoring_zones.save(folder, config)
            app.state.zones_confirmed = True
            app.state.observation_boundary_ns = time.monotonic_ns()
            app.state.lighting = {key: lighting.unavailable() for key in ("driver", "cabin")}
            app.state.driver_tracker.roi = body.driver
            app.state.driver_tracker.reset()
            app.state.driver_face_status = {"state":"waiting_for_driver_frame"}
            app.state.hand_overlay = None
            app.state.intervention = ZoneMonitor(body.cabin)
            app.state.intervention_status = {"state":"unavailable", "advisory":True}
            app.state.intervention_audit_key = None
            app.state.identity_monitor.reset("waiting_for_driver_frame")
            app.state.presentation_status = app.state.presentation.unavailable("Monitoring zones changed.")
            app.state.liveness_status = app.state.liveness.invalidate("Monitoring zones changed.")
            app.state.verification.reset("Monitoring zones changed.")
            changed()
            return config

    @app.post("/api/cameras/config")
    async def configure_cameras(body: CameraConfiguration):
        async with app.state.source_lock:
            return await replace_sources(body)

    async def replace_sources(body):
        active = app.state.store.current()
        if active and active["status"] == "running":
            raise HTTPException(409,"Pause or end the session before changing camera sources.")
        try:
            driver, cabin = parse_source(body.driver), parse_source(body.cabin)
            if driver is not None and driver == cabin: raise ValueError("Driver and cabin sources must be different.")
            if not hasattr(app.state.cameras, "reconfigure"): raise Conflict("Camera configuration is unavailable for this test adapter.")
            worker = asyncio.create_task(asyncio.to_thread(app.state.cameras.reconfigure, driver, cabin))
            try:
                await asyncio.shield(worker)
            except asyncio.CancelledError:
                await worker
                raise
            finally:
                with app.state.camera_security_lock:
                    app.state.observation_boundary_ns = time.monotonic_ns()
                    app.state.frame_guard.last.clear()
                    app.state.zones_confirmed = False
                    app.state.lighting = {key: lighting.unavailable() for key in ("driver", "cabin")}
                    app.state.intervention.reset()
                    app.state.intervention_status = {"state":"unavailable", "advisory":True}
                    app.state.intervention_audit_key = None
                    app.state.hand_overlay = None
                    app.state.driver_tracker.reset()
                    app.state.identity_monitor.reset("waiting_for_driver_frame")
                    app.state.liveness_status = app.state.liveness.invalidate("Camera sources changed.")
                    app.state.presentation_status = app.state.presentation.unavailable("Camera sources changed.")
                    app.state.verification.reset("Camera sources changed.")
            changed(); return {"configured":True, "cameras":app.state.cameras.state()}
        except ValueError as exc: raise HTTPException(422, str(exc)) from exc
        except Conflict as exc: raise HTTPException(409, str(exc)) from exc

    @app.post("/api/identity/select/{candidate_id}")
    async def select_identity_candidate(candidate_id: str):
        with app.state.camera_security_lock:
            try:
                app.state.identity_monitor.select(candidate_id)
                app.state.observation_boundary_ns = time.monotonic_ns()
                app.state.presentation_status = app.state.presentation.unavailable("Candidate changed.")
                app.state.liveness_status = app.state.liveness.invalidate("Candidate selection changed.")
                app.state.verification.reset("Candidate selection changed.", candidate_id=candidate_id)
                changed()
                return app.state.identity_monitor.status
            except KeyError as exc:
                raise HTTPException(404, "Candidate not found or has no enrollment.") from exc

    @app.post("/api/liveness/challenge")
    async def begin_liveness():
        with app.state.camera_security_lock:
            active = app.state.store.current()
            if not active or active["status"] != "running":
                raise HTTPException(409, "Start or resume a session before beginning an active liveness challenge.")
            if app.state.identity_monitor.status.get("state") != "matched" or not app.state.identity_monitor.status.get("confirmed"):
                raise HTTPException(409, "Current driver identity must be confirmed before an active liveness challenge.")
            if app.state.presentation_status.get("state") != "live":
                raise HTTPException(409, "Presentation-attack check must be live before an active liveness challenge.")
            candidate = app.state.identity_monitor.candidate_id
            track = app.state.driver_face_status.get("track_id")
            now = time.monotonic()
            for observation, age in ((app.state.identity_monitor.status, 5), (app.state.presentation_status, 2)):
                if (not candidate or not track or observation.get("candidate_id") != candidate
                        or observation.get("track_id") != track or observation.get("session_id") != active["id"]
                        or not 0 <= now - observation.get("observed_at", -float("inf")) <= age):
                    raise HTTPException(409, "Wait for current identity and PAD observations for the selected driver.")
            app.state.liveness_status = app.state.liveness.begin(session_id=active["id"], candidate_id=app.state.identity_monitor.candidate_id,
                                                                 track_id=app.state.driver_face_status.get("track_id"))
            app.state.liveness_terminal_audit = None
            app.state.store.record_liveness(app.state.liveness_status)
            changed()
            return app.state.liveness_status

    @app.post("/api/candidates")
    async def register_candidate(body: CandidateEnrollment):
        with app.state.camera_security_lock:
            try:
                observation = app.state.identity_engine.observe(body.image_base64)
                candidate = app.state.store.register_candidate(body.display_name, body.consent, observation)
                changed()
                return {"candidate": candidate, "quality": observation.quality}
            except (IdentityError, Conflict) as exc:
                raise HTTPException(422, str(exc)) from exc

    @app.post("/api/candidates/{candidate_id}/authenticate")
    async def authenticate_candidate(candidate_id: str, body: CandidateProbe):
        with app.state.camera_security_lock:
            try:
                observation = app.state.identity_engine.observe(body.image_base64)
                vectors = app.state.store.enrollment_vectors(candidate_id)
                if not vectors:
                    raise Conflict("Candidate has no enrollment samples.")
                score = max(app.state.identity_engine.similarity(vector, observation.embedding) for vector in vectors)
                result = app.state.store.authenticate(candidate_id, observation, score, app.state.identity_engine.threshold)
                changed()
                return result
            except KeyError as exc:
                raise HTTPException(404, "Candidate not found.") from exc
            except (IdentityError, Conflict) as exc:
                raise HTTPException(422, str(exc)) from exc

    @app.delete("/api/candidates/{candidate_id}")
    async def delete_candidate(candidate_id: str):
        with app.state.camera_security_lock:
            try:
                app.state.store.delete_candidate(candidate_id)
                if app.state.identity_monitor.selected_candidate_deleted(candidate_id):
                    app.state.presentation_status = app.state.presentation.unavailable("Candidate deleted.")
                    app.state.liveness_status = app.state.liveness.invalidate("Candidate deleted.")
                    app.state.verification.reset("Candidate deleted.")
                changed()
                return {"deleted": True}
            except KeyError as exc:
                raise HTTPException(404, "Candidate not found.") from exc

    @app.get("/api/cameras/{camera}/frame")
    async def live_frame(camera: Literal["driver","cabin"]):
        frame = app.state.cameras.get_latest(camera)
        if frame is None:
            raise HTTPException(503, "No recent camera frame.")
        return Response(frame.jpeg, media_type="image/jpeg", headers={
            "X-Frame-Seq":str(frame.seq),
            "X-Receipt-Unix-Ms":str(round(datetime.fromisoformat(frame.received_at).timestamp()*1000)),
            "Cross-Origin-Resource-Policy":"same-origin",
            "X-Content-Type-Options":"nosniff",
        })

    @app.get("/api/replay/{session_id}/{seq}/{index}")
    async def replay_image(session_id: str, seq: int, index: int):
        jpeg = app.state.store.replay_image(session_id, seq, index)
        if jpeg is None:
            raise HTTPException(404, "Replay frame missing or inconsistent.")
        return Response(jpeg, media_type="image/jpeg", headers={
            "Cache-Control": "no-store", "Cross-Origin-Resource-Policy": "same-origin",
            "X-Content-Type-Options": "nosniff",
        })

    @app.get("/api/evidence/{session_id}/{seq}/{camera}")
    async def evidence_image(session_id: str, seq: int, camera: Literal["driver","cabin"]):
        jpeg = app.state.store.evidence_image(session_id,seq,camera)
        if jpeg is None:
            raise HTTPException(404, "No verified camera evidence for this event.")
        return Response(jpeg, media_type="image/jpeg", headers={
            "Cross-Origin-Resource-Policy":"same-origin", "X-Content-Type-Options":"nosniff",
        })

    @app.post("/api/session/{action}")
    async def transition(action: Literal["start","pause","resume","end"]):
        if app.state.source_lock.locked():
            raise HTTPException(409, "Wait for camera configuration to finish.")
        with app.state.camera_security_lock:
            try:
                current = app.state.evidence.action(action)
                app.state.observation_boundary_ns = time.monotonic_ns()
                app.state.pedal_adapter.states = dict(current["pedals"])
                if action in {"start", "pause", "resume", "end"}:
                    app.state.lighting = {key: lighting.unavailable() for key in ("driver", "cabin")}
                    app.state.identity_monitor.reset("waiting_for_driver_frame")
                    app.state.driver_tracker.reset()
                    app.state.intervention_audit_key = None
                    app.state.intervention.reset()
                    app.state.intervention_status = {"state":"unavailable", "advisory":True}
                    app.state.hand_overlay = None

                    app.state.liveness_status = app.state.liveness.reset()
                    app.state.liveness_terminal_audit = None
                    app.state.presentation.reset()
                    app.state.presentation_status = app.state.presentation.availability() | {"advisory":True, "temporal_samples":0}
                    app.state.verification.reset("Session started or ended.")
                changed()
                return snapshot(current)
            except Conflict as exc:
                raise HTTPException(409, str(exc)) from exc

    @app.post("/api/pedal")
    async def pedal(body: Pedal):
        try:
            active = app.state.store.current()
            if not active or active["status"] != "running":
                app.state.evidence.pedal(body.pedal, body.pressed)
            accepted = app.state.pedal_adapter.submit(body.pedal, body.pressed)
            current = app.state.last_pedal_state if accepted else snapshot()
            changed()
            return snapshot(current)
        except Conflict as exc:
            raise HTTPException(409, str(exc)) from exc

    @app.get("/api/report/{session_id}")
    async def report(session_id: str):
        try:
            return app.state.store.report(session_id)
        except KeyError as exc:
            raise HTTPException(404, "Session not found.") from exc

    @app.get("/api/report/{session_id}/download.json")
    async def download_report(session_id: str):
        try:
            report_data = app.state.store.report(session_id)
            return JSONResponse(report_data, headers={"Content-Disposition":f'attachment; filename="drive-sentinel-{session_id}.json"'})
        except KeyError as exc:
            raise HTTPException(404, "Session not found.") from exc

    @app.get("/api/report/{session_id}/download.pdf")
    async def download_pdf(session_id: str):
        try:
            return Response(pdf_report(app.state.store.report(session_id)), media_type="application/pdf", headers={"Content-Disposition":f'attachment; filename="drive-sentinel-{session_id}.pdf"'})
        except KeyError as exc: raise HTTPException(404, "Session not found.") from exc

    @app.post("/api/report/{session_id}/sync")
    async def sync_report(session_id: str):
        try:
            result = PostgresSync(os.environ.get("DRIVE_SENTINEL_POSTGRES_DSN")).sync_report(app.state.store.report(session_id))
            return result
        except KeyError as exc:
            raise HTTPException(404, "Session not found.") from exc
        except SyncUnavailable as exc:
            raise HTTPException(503, str(exc)) from exc
        except SyncRejected as exc:
            raise HTTPException(422, str(exc)) from exc

    @app.get("/api/integrity/{session_id}")
    async def integrity(session_id: str):
        return (await report(session_id))["integrity"]

    @app.websocket("/ws")
    async def ws(socket: WebSocket):
        origin = socket.headers.get("origin")
        if origin and origin not in LOCAL_ORIGINS and origin != "http://" + socket.headers.get("host", ""):
            await socket.close(code=1008)
            return
        await socket.accept(subprotocol='ds-auth' if 'ds-auth' in socket.scope.get('subprotocols', []) else None)
        dirty = asyncio.Event()
        listeners.add(dirty)
        reader = asyncio.create_task(socket.receive())
        try:
            while True:
                if time.monotonic() >= socket.scope["examiner_expires"]:
                    await socket.close(code=1008)
                    return
                dirty.clear()
                await socket.send_json(snapshot())
                update = asyncio.create_task(dirty.wait())
                try:
                    done, _ = await asyncio.wait({reader,update}, timeout=0.5, return_when=asyncio.FIRST_COMPLETED)
                    if reader in done:
                        # TestClient and ASGI servers are allowed to cancel a pending
                        # receive as part of closing a WebSocket scope.  That is a
                        # normal client disconnect for this reader task.
                        try:
                            message = reader.result()
                        except asyncio.CancelledError:
                            return
                        if message["type"] == "websocket.disconnect":
                            return
                        reader = asyncio.create_task(socket.receive())
                finally:
                    update.cancel()
                    await asyncio.gather(update, return_exceptions=True)
        except asyncio.CancelledError:
            # Starlette closes TestClient WebSocket scopes by cancelling the
            # endpoint task.  Treat that transport teardown like a disconnect;
            # the finally block still releases every task and listener.  Other
            # exceptions continue to propagate.
            pass
        except (WebSocketDisconnect, OSError):
            pass
        finally:
            listeners.discard(dirty)
            reader.cancel()
            await asyncio.gather(reader, return_exceptions=True)

    dist = Path(__file__).resolve().parents[1] / "ui" / "dist"
    if serve_ui and (dist / "index.html").is_file():
        app.mount("/", StaticFiles(directory=dist, html=True), name="dashboard")
    app.state.runtime_folder = folder
    app.add_middleware(LocalAccess, root=folder)
    return app


app = create_app()
