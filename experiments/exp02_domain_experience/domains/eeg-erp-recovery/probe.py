"""Validate stimulus headers, participant grouping, multi-electrode epochs and sampling."""
from collections import Counter
import gzip
import json
from pathlib import Path
import sys
import tarfile

import numpy as np


def check(resources):
    conditions = Counter()
    participants = set()
    complete = 0
    with tarfile.open(resources / "data/object_recognition.tar.gz", "r|gz") as archive:
        for entry in archive:
            if not entry.isfile() or not entry.name.endswith(".gz"):
                continue
            with gzip.GzipFile(fileobj=archive.extractfile(entry)) as trial:
                header = [trial.readline().decode() for _ in range(4)]
                assert "3.906" in header[2]
                conditions[header[3].split(",")[0].strip("# ")] += 1
                participants.add(header[0].split(".")[0].strip("# "))
                if complete == 0:
                    values = np.loadtxt(trial, comments="#", usecols=(2, 3))
                    assert values.shape == (64 * 256, 2) and np.isfinite(values).all()
                    assert np.array_equal(values[:256, 0], np.arange(256))
                    complete += 1
    assert len(participants) == 20 and sum(conditions.values()) == 600 and complete
    return dict(source="UCI SUNY SMNI TRAIN", participants=len(participants),
                trials_by_recorded_condition=dict(conditions), sampling_hz=256,
                fully_parsed_example_shape=[64, 256])


if __name__ == "__main__":
    print(json.dumps(check(Path(sys.argv[1])), indent=2))
