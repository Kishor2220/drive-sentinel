"""Package committed source and the assets referenced by the production index."""
import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path
from zipfile import ZipFile, ZIP_DEFLATED


def package(destination):
    if destination.suffix.lower() != ".zip":
        raise ValueError("Choose a .zip destination")
    tracked = subprocess.check_output(["git", "ls-tree", "-rz", "--name-only", "HEAD"]).decode().split("\0")
    index = Path("ui/dist/index.html")
    assets = re.findall(r'(?:href|src)="/(assets/[\w.-]+\.(?:js|css))"', index.read_text(encoding="utf-8"))
    if not any(a.endswith(".js") for a in assets):
        raise ValueError("Build the production UI before packaging.")
    with tempfile.NamedTemporaryFile(dir=destination.parent, suffix=".tmp", delete=False) as tmp:
        staging = Path(tmp.name)
    try:
        with ZipFile(staging, "w", compression=ZIP_DEFLATED) as archive:
            for name in filter(None, tracked):
                data = subprocess.check_output(["git", "show", "HEAD:" + name])
                archive.writestr("drive-sentinel/" + name, data)
            for path in [index, *(index.parent / a for a in assets)]:
                archive.write(path, "drive-sentinel/" + path.as_posix())
        with ZipFile(staging) as archive:
            if archive.testzip():
                raise ValueError("Archive integrity check failed.")
        os.replace(staging, destination)
    finally:
        staging.unlink(missing_ok=True)


if __name__ == "__main__":
    package(Path(sys.argv[1]).resolve())
