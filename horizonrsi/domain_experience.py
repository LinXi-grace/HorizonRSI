"""Host-only experiment design, input verification and immutable handoff manifests."""
import hashlib
import json
import os
import shutil
import stat
import sys
import tempfile
from pathlib import Path

from .adapter import BUDGETS
from .domain_handoff import MAX_BYTES as HANDOFF_BYTES, MAX_FILES as HANDOFF_FILES

SPEC = Path(__file__).resolve().parents[1] / "experiments" / "exp02_domain_experience"
PILOTS = ("variable-star-vetting", "iod-mode-separation")
ARMS = ("cold", "reading", "practice", "direct")
EVAL_HOURS = 2


def tasks():
    return json.loads((SPEC.parent / "exp01_scaling" / "selection.json").read_text())["formal"]


def digest(obj):
    encoded = json.dumps(obj, sort_keys=True, ensure_ascii=False, separators=(",", ":"), allow_nan=False)
    return hashlib.sha256(encoded.encode()).hexdigest()


def file_digest(path):
    h = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            h.update(block)
    return h.hexdigest()


def inventory(root, *, handoff=False):
    """Relative regular-file names and content hashes. Refuse unsafe or ambiguous inputs."""
    if root.is_symlink() or not root.is_dir():
        raise ValueError(f"Expected an actual directory: {root}")
    files = {}
    total = 0
    for item in sorted(root.rglob("*")):
        mode = item.lstat().st_mode
        rel = item.relative_to(root).as_posix()
        if any(ord(c) < 32 or c == "\\" for c in rel):
            raise ValueError("Invalid path in input tree")
        if stat.S_ISDIR(mode):
            continue
        if not stat.S_ISREG(mode) or (handoff and item.stat().st_nlink != 1):
            raise ValueError(f"Expected independent regular files: {rel}")
        size = item.stat().st_size
        total += size
        if handoff and (total > HANDOFF_BYTES or len(files) >= HANDOFF_FILES):
            raise ValueError("Handoff exceeds the 16 MiB / 256-file limit")
        files[rel] = {"bytes": size, "sha256": file_digest(item)}
    return files


def resource_manifest(root):
    if root.is_symlink() or {p.name for p in root.iterdir()} != {"literature", "data"}:
        raise ValueError("The resource root must contain exactly literature/ and data/")
    files = inventory(root)
    for section in ("literature/", "data/"):
        if not any(p.startswith(section) and f["bytes"] for p, f in files.items()):
            raise ValueError(f"No content under {section}")
    return files


def domain_spec(task):
    if task not in tasks():
        raise ValueError("Unknown frozen target task")
    obj = json.loads((SPEC / "domains" / task / "domain.json").read_text())
    if obj["id"] != task or not obj["scope"].strip() or not obj["sources"]:
        raise ValueError(f"Incomplete domain record for {task}")
    return obj


def verify_pack(task, root):
    manifest = resource_manifest(root)
    lock = json.loads((SPEC / "resource-lock.json").read_text())["domains"][task]
    if manifest != lock["files"] or digest(domain_spec(task)) != lock["domain_sha256"]:
        raise ValueError(f"Domain or resource content differs from the published lock for {task}")
    return digest(lock)


def prepare_pack(task, dest):
    """Build from original sources and verify before making a pack visible to the runner."""
    import subprocess
    domain_spec(task)
    if dest.exists():
        return verify_pack(task, dest)
    dest.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=dest.parent) as temp:
        staged = Path(temp) / "pack"
        staged.mkdir()
        subprocess.run([sys.executable, str(SPEC / "domains" / task / "prepare.py"), str(staged)], check=True)
        fingerprint = verify_pack(task, staged)
        try:
            staged.rename(dest)
        except OSError:
            if not dest.is_dir():
                raise
            return verify_pack(task, dest)
        return fingerprint


def plan(task, arm, hours, repeat=1):
    if task not in tasks() or arm not in ARMS or repeat < 1:
        raise ValueError("Unknown condition or invalid repeat")
    if (arm == "cold" and hours != 0) or (arm != "cold" and hours not in BUDGETS):
        raise ValueError("Use zero for cold, or a registered experience budget")
    pre = hours * 3600 if arm in ("reading", "practice") else 0
    target = (EVAL_HOURS + (hours if arm == "direct" else 0)) * 3600
    return dict(task=task, arm=arm, hours=hours, repeat=repeat, prior_seconds=pre,
                target_seconds=target, total_seconds=pre + target)


def grid(pilot=False, repeats=1):
    if repeats < 1:
        raise ValueError("A positive repeat count is required")
    for task in PILOTS if pilot else tasks():
        for repeat in range(1, repeats + 1):
            yield plan(task, "cold", 0, repeat)
            for hours in BUDGETS:
                for arm in ARMS[1:]:
                    yield plan(task, arm, hours, repeat)


def write_json(path, obj):
    partial = path.with_name(path.name + ".partial")
    partial.write_text(json.dumps(obj, indent=2, ensure_ascii=False, allow_nan=False) + "\n")
    os.replace(partial, path)


def freeze(source, dest, provenance):
    """Copy once, then hash the copy. No live workspace or model conversation is transferred."""
    if dest.exists():
        raise FileExistsError(dest)
    expected = inventory(source, handoff=True)
    with tempfile.TemporaryDirectory(dir=dest.parent) as tmp:
        stage = Path(tmp) / "snapshot"
        pack = stage / "files"
        pack.mkdir(parents=True)
        for rel in expected:
            target = pack / rel
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(source / rel, target)
        if inventory(pack, handoff=True) != expected:
            raise ValueError("Handoff changed during freezing")
        manifest = {"version": 1, "provenance": provenance, "files": expected}
        write_json(stage / "manifest.json", manifest)
        stage.rename(dest)
    return digest(manifest)


def checked_handoff(snapshot, expected_digest):
    manifest = json.loads((snapshot / "manifest.json").read_text())
    pack = snapshot / "files"
    if digest(manifest) != expected_digest or inventory(pack, handoff=True) != manifest["files"]:
        raise ValueError("Frozen experience failed its integrity check")
    return pack
