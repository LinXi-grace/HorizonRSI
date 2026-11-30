from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from prepare_sources import run

if __name__ == "__main__":
    run(Path(__file__).with_name("domain.json"))
