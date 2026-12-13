"""Download verified, manifest-listed models once into a local cache.

Milestone 2 has an intentionally empty manifest: it performs no model download.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import time
from pathlib import Path
from urllib.request import urlopen


def default_cache() -> Path:
    base = Path(os.environ.get("LOCALAPPDATA", Path.home())) / "DriveSentinel" / "models"
    return Path(os.environ.get("DRIVE_SENTINEL_MODEL_CACHE", base))


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def check_runtime_model(path, name):
    manifest = Path(__file__).resolve().parents[1] / "models" / "manifest.json"
    entries = json.loads(manifest.read_text(encoding="utf-8"))["models"]
    expected = next(item["sha256"] for item in entries if item["name"] == name)
    return path.is_file() and sha256_file(path) == expected


def fetch(manifest: Path, cache: Path, retries: int = 3) -> list[Path]:
    entries = json.loads(manifest.read_text(encoding="utf-8")).get("models", [])
    if not isinstance(entries, list):
        raise ValueError("manifest models must be a list")
    cache.mkdir(parents=True, exist_ok=True)
    ready = []
    for item in entries:
        if not isinstance(item, dict) or not all(isinstance(item.get(k), str) for k in ("name", "url", "version", "license", "sha256")):
            raise ValueError("each model requires name, url, version, license and sha256")
        expected = item["sha256"].lower()
        if len(expected) != 64 or any(c not in "0123456789abcdef" for c in expected):
            raise ValueError(f"invalid SHA-256 for {item['name']}")
        target = cache / item.get("filename", f"{item['name']}-{item['version']}")
        if target.is_file() and sha256_file(target) == expected:
            ready.append(target)
            continue
        temporary = target.with_suffix(target.suffix + ".part")
        failure = None
        for attempt in range(max(1, retries)):
            temporary.unlink(missing_ok=True)
            try:
                with urlopen(item["url"], timeout=30) as response, temporary.open("xb") as output:
                    while block := response.read(1024 * 1024):
                        output.write(block)
                if sha256_file(temporary) != expected:
                    raise ValueError(f"checksum mismatch for {item['name']}")
                temporary.replace(target)  # Atomic promotion only after verification.
                failure = None
                break
            except Exception as exc:
                failure = exc
                temporary.unlink(missing_ok=True)
                if attempt + 1 < max(1, retries):
                    time.sleep(.5 * (attempt + 1))
        if failure is not None:
            raise RuntimeError(f"unable to fetch verified model {item['name']}") from failure
        ready.append(target)
    return ready


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--manifest", type=Path, default=Path("models/manifest.json"))
    parser.add_argument("--cache", type=Path, default=default_cache())
    options = parser.parse_args()
    for model in fetch(options.manifest, options.cache):
        print(model)
