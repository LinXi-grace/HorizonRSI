"""Runs inside the stopped-research Docker workspace, before verifier startup."""
import json
import os
import stat
import sys
import tarfile
from pathlib import Path


def collect(started, output):
    # Keep task-created code, intermediate artifacts and notes without exporting
    # the image, original datasets, OS files, links, or arbitrary /root secrets.
    roots = ("/app", "/workspace", "/work", "/logs/artifacts")
    cap = 256 * 1024 * 1024
    total = 0
    omitted = []
    recorded = []
    with tarfile.open(output, "w:gz", compresslevel=1) as archive:
        for root in roots:
            for directory, _, files in os.walk(root, followlinks=False):
                for name in sorted(files):
                    path = Path(directory) / name
                    info = path.lstat()
                    if not stat.S_ISREG(info.st_mode) or max(info.st_mtime, info.st_ctime) < started:
                        continue
                    if total + info.st_size > cap:
                        omitted.append(str(path))
                        continue
                    archive.add(str(path), arcname=str(path).lstrip("/"), recursive=False)
                    recorded.append(str(path))
                    total += info.st_size
    Path(str(output)+".json").write_text(json.dumps({"roots":roots,"size_cap_bytes":cap,
        "included_bytes":total,"included":recorded,"omitted_over_cap":omitted}))


if __name__ == "__main__":
    collect(float(sys.argv[1]),sys.argv[2])
