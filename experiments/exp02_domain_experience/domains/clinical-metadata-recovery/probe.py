"""Verify that the expression matrix and within-person sample-pair keys can be joined."""
import csv
import gzip
import json
from pathlib import Path
import re
import sys

import numpy as np


def check(resources):
    source = resources / "data/GSE8671_series_matrix.txt.gz"
    with gzip.open(source, "rt") as stream:
        rows = csv.reader(stream, delimiter="\t")
        for row in rows:
            if not row:
                continue
            if row[0] == "!Sample_title":
                titles = row[1:]
            if row[0] == "!series_matrix_table_begin":
                break
        header = next(rows)[1:]
        matrix = np.array([row[1:] for row in rows if row and row[0] != "!series_matrix_table_end"], dtype=float)
    assert matrix.shape == (54675, 64) and np.isfinite(matrix).all()
    assert len(set(header)) == len(titles) == matrix.shape[1]
    pairs = {}
    for idx, title in enumerate(titles):
        patient = re.search(r"patient #(\d+)", title).group(1)
        tissue = "normal" if "normal mucosa" in title else "adenoma" if "adenoma" in title else None
        assert tissue and tissue not in pairs.setdefault(patient, {})
        pairs[patient][tissue] = idx
    assert len(pairs) == 32 and all(set(pair) == {"normal", "adenoma"} for pair in pairs.values())
    return dict(source="GSE8671", probe_sets=matrix.shape[0], biopsies=matrix.shape[1],
                complete_patient_pairs=len(pairs), finite_measurements=int(np.isfinite(matrix).sum()))


if __name__ == "__main__":
    print(json.dumps(check(Path(sys.argv[1])), indent=2))
