"""Curator probe for between-site differences and overlapping rater coverage."""
import argparse
from collections import Counter, defaultdict
import csv
import json
from pathlib import Path

import numpy as np


def probe(root):
    site_cnr = defaultdict(list)
    agreement = Counter()
    with (root / "anatomical_quality.csv").open() as src:
        rows = list(csv.DictReader(src))
    for r in rows:
        if r["cnr"]:
            site_cnr[r["site"]].append(float(r["cnr"]))
        if r["rater_1"] and r["rater_2"]:
            agreement[r["rater_1"] == r["rater_2"]] += 1
    medians = [np.median(values) for values in site_cnr.values()]
    return {"images": len(rows), "sites": len(site_cnr),
            "site_median_contrast_to_noise_range": [round(float(x), 3) for x in [min(medians), max(medians)]],
            "paired_raters_1_2": sum(agreement.values()), "exact_agreements": agreement[True]}


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("data", type=Path)
    print(json.dumps(probe(parser.parse_args().data), indent=2))
