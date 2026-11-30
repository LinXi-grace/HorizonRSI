from pathlib import Path
import shutil
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from _verified_sources import build


def prepare(inputs, dest):
    for name, path in inputs.items():
        shutil.copyfile(path, dest / name)


if __name__ == "__main__":
    build(__file__, prepare)
