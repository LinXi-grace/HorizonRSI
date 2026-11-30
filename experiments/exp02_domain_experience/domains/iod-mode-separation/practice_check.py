"""Curator-side example. Analyze only the independent practice data."""
import argparse
from collections import Counter, defaultdict
import csv
import json
from pathlib import Path

import numpy as np


def centered(values, month):
    return np.array([v - np.mean(values[month == m]) for m, v in zip(month, values)])


def check(data):
    with (data / "soi_monthly.csv").open() as handle:
        soi = {(int(r["year"]), int(r["month"])): float(r["soi"])
               for r in csv.DictReader(handle) if r["soi"]}
    sites = (-110, -140, 165)
    groups = {s: defaultdict(list) for s in sites}
    total = Counter()
    humidity = Counter()
    with (data / "buoys.csv").open() as handle:
        for r in csv.DictReader(handle):
            year, month = map(int, r["date"][:7].split("-"))
            era = "before_1992" if year < 1992 else "from_1992"
            total[era] += 1
            humidity[era] += bool(r["humidity"])
            if not r["sst"] or not r["longitude"] or not r["latitude"]:
                continue
            if abs(float(r["latitude"])) > 0.5:
                continue
            for site in sites:
                if abs(float(r["longitude"]) - site) < 1:
                    groups[site][year, month].append(float(r["sst"]))
    # Identical calendar months prevent different observing windows from
    # masquerading as a spatial difference in the correlations.
    dates = sorted(set.intersection(*[{key for key, values in group.items()
                                      if len(values) >= 10} for group in groups.values()], set(soi)))
    months = np.array([m for _, m in dates])
    years = np.array([y for y, _ in dates])
    correlations = {}
    masks = {"all_shared_months": np.ones(len(dates), dtype=bool),
             "before_1997": years < 1997}
    for label, keep in masks.items():
        # Re-estimate each climatology separately within the indicated sample.
        index = centered(np.array([soi[d] for d in dates])[keep], months[keep])
        by_site = {}
        for site, group in groups.items():
            sst = np.array([np.mean(group[d]) for d in dates])[keep]
            anomaly = centered(sst, months[keep])
            by_site[str(site)] = round(float(np.corrcoef(anomaly, index)[0, 1]), 4)
        correlations[label] = {"months": int(keep.sum()), "sst_soi_r_by_longitude": by_site}
    return {"daily_rows": sum(total.values()), "shared_first": dates[0], "shared_last": dates[-1],
            "humidity_observation_fraction": {e: round(humidity[e]/total[e], 4) for e in total},
            "correlations": correlations}


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("data", type=Path)
    print(json.dumps(check(parser.parse_args().data), indent=2))
