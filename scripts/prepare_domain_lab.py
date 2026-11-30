"""Build the clean, shared offline domain-practice guest on a POSIX volume."""
import argparse
import hashlib
import shutil
import tempfile
from pathlib import Path

from prepare_bwrap_fixture import clone, copy, install_wheels, shared_objects

LOCK = {
    "numpy-2.1.3": "2312b2aa89e1f43ecea6da6ea9a810d06aae08321609d8dc0d0eda6d946a541b",
    "scipy-1.14.1": "8f9ea80f2e65bdaa0b7627fb00cbeb2daf163caa015e59b7516395fe3bd1e066",
}


def build(roots, wheelhouse):
    base = roots / "terminus-smoke/agent"
    # Refuse reusing any benchmark agent, authored solution or test payload.
    for name in ("app", "root", "tests", "solution", "logs", "artifacts", "tmp"):
        if any((base / name).iterdir()):
            raise ValueError(f"Expected empty {name} in generic base")
    target = roots / "domain-lab"
    if target.exists():
        raise FileExistsError(target)
    wheels = []
    for name, digest in LOCK.items():
        wheel, = wheelhouse.glob(name + "-*.whl")
        with wheel.open("rb") as stream:
            actual = hashlib.file_digest(stream, "sha256").hexdigest()
        if actual != digest:
            raise ValueError(wheel.name)
        wheels.append(wheel)
    with tempfile.TemporaryDirectory(dir=roots.parent) as scratch:
        staging = Path(scratch) / "domain-lab"
        staging.mkdir()
        root = staging / "agent"
        clone(base, root)
        install_wheels(wheels, root / "opt/python/lib/python3.12/site-packages")
        executable = Path(shutil.which("pdftotext") or "/usr/bin/pdftotext")
        copy(executable, root / "usr/bin/pdftotext")
        for lib in shared_objects(executable):
            copy(lib, root / str(lib).lstrip("/"))
        staging.rename(target)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--roots", required=True, type=Path)
    p.add_argument("--wheelhouse", required=True, type=Path)
    args = p.parse_args()
    build(args.roots.resolve(), args.wheelhouse.resolve())
