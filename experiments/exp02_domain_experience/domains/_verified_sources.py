"""Build independent offline packs from pinned public sources (standard library + curl)."""
from pathlib import Path
from tempfile import NamedTemporaryFile, TemporaryDirectory
import argparse
import hashlib
import json
import os
import shutil
import subprocess


def digest(path):
    with path.open("rb") as raw:
        return hashlib.file_digest(raw, "sha256").hexdigest()


def acquire(spec, cache):
    path = cache / spec["name"]
    expected = spec.get("sha256")
    if path.is_file() and (not expected or digest(path) == expected):
        return path
    with NamedTemporaryFile(dir=cache, delete=False) as tmp:
        downloaded = Path(tmp.name)
    try:
        subprocess.run(["curl", "--fail", "--silent", "--show-error", "--location",
                        "--retry", "2", "--max-time", "180", "--output", str(downloaded),
                        spec["url"]], check=True)
        if expected and digest(downloaded) != expected:
            raise ValueError(f"Source changed: {spec['name']} (SHA-256)")
        downloaded.replace(path)
    finally:
        downloaded.unlink(missing_ok=True)
    return path


def build(module, transform):
    parser = argparse.ArgumentParser(description="Materialize a frozen domain pack.")
    parser.add_argument("output", type=Path)
    parser.add_argument("--cache", type=Path)
    args = parser.parse_args()
    here = Path(module).resolve().parent
    manifest = json.loads((here / "domain.json").read_text())
    default_cache = here.parents[3] / ".runtime" / "exp02_source_cache" / here.name / "downloads"
    cache = (args.cache or default_cache).resolve()
    cache.mkdir(parents=True, exist_ok=True)
    target = args.output.resolve()
    if cache == target or cache.is_relative_to(target):
        raise ValueError("Download cache must be outside the participant pack")
    target.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=target.parent) as stage:
        tmp = Path(stage) / "pack"
        data = tmp / "data"
        lit = tmp / "literature"
        data.mkdir(parents=True)
        lit.mkdir()
        inputs = {}
        for spec in manifest["sources"]:
            if "name" not in spec:
                continue
            path = acquire(spec, cache)
            if spec["kind"] == "paper":
                shutil.copyfile(path, lit / spec["output"])
            else:
                inputs[spec["name"]] = path
        transform(inputs, data)
        shutil.copyfile(here / "readings.md", lit / "readings.md")
        shutil.copyfile(here / "dictionary.md", data / "dictionary.md")
        checksums = lambda directory: {str(p.relative_to(directory)): digest(p)
                                       for p in directory.rglob("*") if p.is_file()}
        if target.exists():
            if target.is_dir() and not any(target.iterdir()):
                target.rmdir()
            elif target.is_dir() and checksums(target) == checksums(tmp):
                return
            else:
                raise FileExistsError(f"Existing pack differs: {target}")
        os.rename(tmp, target)
