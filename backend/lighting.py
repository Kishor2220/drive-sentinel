"""Advisory exposure heuristics for original camera frames.

Thresholds are starting values for stationary trials, not a biometric
confidence score or a calibrated measure of lux. No evidence is modified.
"""
from io import BytesIO

import numpy as np
from PIL import Image


def unavailable(detail="Waiting for a fresh camera observation."):
    return {"state": "unavailable", "usable": False, "detail": detail}


def assess(luminance, box=None):
    """Assess a grayscale thumbnail, optionally restricted to a normalized box."""
    data = np.asarray(luminance)
    if data.ndim != 2 or not data.size:
        raise ValueError("Expected a nonempty luminance image")
    if box is not None:
        x, y, w, h = box
        height, width = data.shape
        if not (0 <= x < x+w <= 1 and 0 <= y < y+h <= 1):
            return unavailable("Invalid face region for exposure assessment.")
        data = data[int(y*height):max(int(y*height)+1, int((y+h)*height)),
                    int(x*width):max(int(x*width)+1, int((x+w)*width))]
    p10, p50, p90 = (float(v) for v in np.percentile(data, [10, 50, 90]))
    dark, bright = float(np.mean(data <= 12)), float(np.mean(data >= 243))
    if p90 < 25 or dark >= .85:
        state, detail = "insufficient_light", "Too dark; reliable observation unavailable."
    elif p10 > 235 or bright >= .85:
        state, detail = "overexposed", "Too bright; reliable observation unavailable."
    elif dark + bright >= .90:
        state, detail = "clipped", "Extreme shadows and highlights; reliable observation unavailable."
    elif p50 < 55 or dark >= .30:
        state, detail = "dim", "Dim or shadowed view; accuracy may be reduced."
    elif p50 > 205 or bright >= .30:
        state, detail = "bright", "Bright or backlit view; accuracy may be reduced."
    else:
        state, detail = "no_extreme_exposure", "No extreme exposure detected; accuracy is not established."
    return {"state": state, "usable": state in {"dim", "bright", "no_extreme_exposure"},
            "detail": detail, "median_luma": round(p50, 1),
            "dark_fraction": round(dark, 3), "bright_fraction": round(bright, 3)}


def thumbnail(image):
    return np.asarray(image.convert("L").resize((160, 120)), dtype=np.uint8)


def assess_jpeg(jpeg):
    with Image.open(BytesIO(jpeg), formats=("JPEG",)) as image:
        if image.width * image.height > 12_000_000:
            raise ValueError("Invalid camera dimensions")
        image.load()
        return assess(thumbnail(image))


def enhance_for_replay(jpeg):
    """Experimental bounded low-light preprocessing; never used for live PAD,
    identity, liveness, or stored evidence. Extreme exposure stays unmodified.
    """
    quality = assess_jpeg(jpeg)
    if quality["state"] != "dim":
        return jpeg
    import cv2
    image = cv2.imdecode(np.frombuffer(jpeg, dtype=np.uint8), cv2.IMREAD_COLOR)
    if image is None:
        raise ValueError("Invalid camera JPEG")
    color = cv2.cvtColor(image, cv2.COLOR_BGR2YCrCb)
    # Bounded gamma followed by limited local contrast enhancement.
    luma = color[:, :, 0]
    gamma = float(np.clip(np.log(90/255) / np.log(max(1, quality["median_luma"])/255), .55, .9))
    lut = np.round(((np.arange(256)/255)**gamma)*255).astype(np.uint8)
    corrected = cv2.LUT(luma, lut)
    local = cv2.createCLAHE(clipLimit=2.0, tileGridSize=(8, 8)).apply(corrected)
    color[:, :, 0] = cv2.addWeighted(corrected, .7, local, .3, 0)
    ok, encoded = cv2.imencode(".jpg", cv2.cvtColor(color, cv2.COLOR_YCrCb2BGR),
                               [cv2.IMWRITE_JPEG_QUALITY, 95])
    if not ok:
        raise ValueError("Enhanced JPEG could not be encoded")
    return encoded.tobytes()
