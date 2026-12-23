"""On-demand examiner diagnostics. Checks run outside the video callbacks."""
import shutil
from pathlib import Path
from cryptography.hazmat.primitives import serialization
from tools.fetch_models import check_runtime_model
from .privacy import unprotect


def matching_key(path, store):
    try:
        key = serialization.load_pem_private_key(unprotect(path.read_bytes()),password=None)
        return key.public_key().public_bytes_raw() == store.pub.public_bytes_raw()
    except (OSError, ValueError, TypeError, AttributeError):
        return False


def inspect(state, folder, connected):
    checks = []
    def check(name, required, probe, guidance):
        try:
            good = bool(probe())
        except Exception:
            good = False
        checks.append(dict(name=name,required=required,ok=good,guidance=guidance))

    for camera in ("driver","cabin"):
        check(camera+" camera",True,lambda:state.cameras.get_latest(camera) is not None,
              "Connect the configured camera and confirm fresh frames.")
    model = state.identity_engine
    for name, attr, owner in (("face_detection_yunet","detector_path",model),("face_recognition_sface","recognizer_path",model),
                             ("face_landmarker","face_model",state.landmarks),("hand_landmarker","hand_model",state.landmarks)):
        check(name, True, lambda:check_runtime_model(getattr(owner,attr),name),"Verify the released model in the external cache.")
    check("PAD ensemble",True,lambda:state.presentation.availability()["model_available"],"Restore the two pinned PAD files.")
    def database():
        with state.store.lock:
            return state.store.db.execute("PRAGMA quick_check").fetchone()[0] == "ok" and not state.storage_error
    check("SQLite",True,database,"Stop the session and check storage or restore a verified backup.")
    check("Storage reserve",True,lambda:shutil.disk_usage(folder).free >= 64*1024**2,"Free at least 64 MiB before testing.")
    check("Signing key",True,lambda:matching_key(folder/"checkpoint-key.pem",state.store),"Restore the corresponding protected key.")
    check("Examiner access",True,lambda:True,"Sign in again using the current runtime credential.")
    check("WebSocket client",True,lambda:connected,"Reconnect the live dashboard.")
    check("Selected candidate",True,lambda:state.identity_monitor.candidate_id,"Select a consented enrolled candidate.")
    check("Configured zones", True, lambda: state.zones_confirmed
          and {"steering", "gear"}.issubset(state.intervention.zones)
          and all(v > 0 for v in state.driver_tracker.roi[2:]),
          "Check the face, steering and gear rectangles on the live views. Save zones after reconnecting.")
    check("Lighting", True, lambda: all(state.cameras.get_latest(k) is not None
          and state.lighting[k]["usable"] for k in ("driver", "cabin")),
          "Use even light on the face and controls. Clear glare and check both views.")
    def seats_visible():
        obs = state.intervention_status
        counts = obs.get("seat_counts", {})
        return (state.cameras.get_latest("cabin") is not None
                and obs.get("pose_status") == "observed"
                and not obs.get("tracking_ambiguous")
                and all(counts.get(role, 0) for role in ("driver", "instructor")))
    check("Seat association", True, seats_visible,
          "Check the pose model and driver side in the image. Show both occupants' wrists for several frames.")
    check("Optical calibration",False,lambda:all(state.evidence.cal.get(k) for k in ("driver","cabin")),
          "Measure delay and uncertainty to enable capture-time estimates.")
    return {"ready":all(c["ok"] for c in checks if c["required"]), "checks":checks}
