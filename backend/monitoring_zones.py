"""Persist validated normalized monitoring rectangles in the private runtime."""
import json
import math
import os
import tempfile

from .intervention import DEFAULT_ZONES


def validate(driver, cabin):
    def coordinates(values):
        if len(values) != 4 or any(type(v) not in (int, float) or not math.isfinite(v) for v in values):
            raise ValueError("Each rectangle needs four finite coordinates.")
        return tuple(values)

    x, y, w, h = coordinates(driver)
    if not (0 <= x < x+w <= 1 and 0 <= y < y+h <= 1):
        raise ValueError("Driver rectangle must fit within the image.")
    if not 1 <= len(cabin) <= 12:
        raise ValueError("Configure between one and twelve cabin zones.")
    for name, rect in cabin.items():
        if not isinstance(name, str) or not 1 <= len(name.strip()) <= 40 or name != name.strip() or not name.isprintable():
            raise ValueError("Supply a distinct, printable name for each cabin zone.")
        left, top, right, bottom = coordinates(rect)
        if not (0 <= left < right <= 1 and 0 <= top < bottom <= 1):
            raise ValueError("Cabin rectangles must fit within the image.")
    return {"driver":driver, "cabin":cabin}


def load(folder, driver):
    path = folder / "monitoring-zones.json"
    if not path.exists():
        return {"driver":driver, "cabin":DEFAULT_ZONES}
    return validate(**json.loads(path.read_text(encoding="utf-8")))


def save(folder, config):
    with tempfile.NamedTemporaryFile(dir=folder, delete=False) as stream:
        path = stream.name
    try:
        with open(path, "w", encoding="utf-8") as stream:
            json.dump(config, stream)
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(path, folder / "monitoring-zones.json")
    finally:
        if os.path.exists(path):
            os.unlink(path)
