"""Fetch locked public sources and build a clean, offline reading/practice package."""
from __future__ import annotations

import concurrent.futures
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile


def digest(path: Path) -> str:
    sha = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1 << 20), b""):
            sha.update(block)
    return sha.hexdigest()


def inventory(path: Path) -> dict[str, str]:
    return {str(p.relative_to(path)): digest(p) for p in path.rglob("*") if p.is_file()}


def acquire(item, output: Path, cache: Path):
    destination = output / item["path"]
    destination.parent.mkdir(parents=True, exist_ok=True)
    checksum = item["sha256"]
    blob = cache / checksum
    if not blob.is_file() or digest(blob) != checksum:
        with tempfile.NamedTemporaryFile(dir=cache) as temp:
            subprocess.run(["curl", "-fLsS", "--retry", "2", "--connect-timeout", "15",
                            "--max-time", "300", item["url"], "-o", temp.name], check=True)
            if digest(Path(temp.name)) != checksum:
                raise ValueError(f"Source changed: {item['url']}")
            # Concurrent preparations use the same canonical bytes.
            with tempfile.NamedTemporaryFile(dir=cache, delete=False) as staged:
                candidate = Path(staged.name)
            try:
                shutil.copyfile(temp.name, candidate)
                os.replace(candidate, blob)
            finally:
                candidate.unlink(missing_ok=True)
    shutil.copyfile(blob, destination)
    if destination.suffix == ".pdf":
        text = destination.with_suffix(".txt")
        subprocess.run(["pdftotext", "-enc", "UTF-8", str(destination), str(text)], check=True)
        if text.stat().st_size < 1000:
            raise ValueError(f"Paper text unavailable: {destination.name}")


def prepare(domain_file: Path, output: Path):
    domain = json.loads(domain_file.read_text())
    output = output.resolve()
    output.parent.mkdir(parents=True, exist_ok=True)
    cache = Path(os.environ.get("HORIZONRSI_SOURCE_CACHE", Path.home() / ".cache/horizonrsi/sources"))
    cache.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=output.parent) as tmp:
        staged = Path(tmp) / "package"
        for part in ("data", "literature"):
            (staged / part).mkdir(parents=True)
        with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool:
            list(pool.map(lambda item: acquire(item, staged, cache), domain["sources"]))
        (staged / "literature/READING.md").write_text((domain_file.parent / "reading.md").read_text())
        (staged / "data/DATA.md").write_text((domain_file.parent / "data.md").read_text())
        if output.exists() and any(output.iterdir()):
            if inventory(staged) != inventory(output):
                raise ValueError(f"Existing package differs at {output}; use a fresh destination")
        else:
            os.replace(staged, output)
    print(f"Prepared {len(inventory(output))} files in {output}")


def run(domain_file: Path):
    if len(sys.argv) != 2:
        raise SystemExit("Usage: python prepare.py OUTPUT_DIRECTORY")
    prepare(domain_file, Path(sys.argv[1]))
