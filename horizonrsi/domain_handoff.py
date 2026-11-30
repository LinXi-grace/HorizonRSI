"""Small dependency-free envelope, shared by the coordinator and isolated Python guest."""
import base64
import json
import stat
import sys
from pathlib import Path, PurePosixPath

MAX_FILES = 256
MAX_BYTES = 16 * 1024 * 1024


def iter_files(root, count=MAX_FILES, limit=MAX_BYTES):
    root = Path(root)
    if root.is_symlink() or not root.is_dir():
        raise ValueError("Expected a real directory")
    total = 0
    files = 0
    for path in sorted(root.rglob("*")):
        mode = path.lstat().st_mode
        if stat.S_ISDIR(mode):
            continue
        if any(ord(c) < 32 or c == chr(92) for c in path.relative_to(root).as_posix()):
            raise ValueError("Invalid transfer path")
        if not stat.S_ISREG(mode) or path.stat().st_nlink != 1:
            raise ValueError("Only regular files and directories can be carried")
        total += path.stat().st_size
        files += 1
        if files > count or total > limit:
            raise ValueError("Transfer exceeds channel capacity")
        yield path


def save_envelope(text, dest):
    obj = json.loads(text)
    if not isinstance(obj, dict) or len(obj) > MAX_FILES:
        raise ValueError("Invalid handoff")
    total = 0
    dest.mkdir(mode=0o700, exist_ok=False)
    for name, encoded in obj.items():
        path = PurePosixPath(name)
        if path.is_absolute() or ".." in path.parts or path.as_posix() != name or not path.parts:
            raise ValueError("Invalid handoff path")
        data = base64.b64decode(encoded, validate=True)
        total += len(data)
        if total > MAX_BYTES:
            raise ValueError("Transfer exceeds channel capacity")
        dst = dest / name
        dst.parent.mkdir(parents=True, exist_ok=True)
        with dst.open("xb") as writer:
            writer.write(data)
    return {"files": len(obj), "bytes": total}


if __name__ == "__main__":
    root = Path(sys.argv[1])
    items = {p.relative_to(root).as_posix(): base64.b64encode(p.read_bytes()).decode("ascii")
             for p in iter_files(root)}
    print(json.dumps(items))
