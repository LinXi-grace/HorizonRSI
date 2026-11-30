"""Curator probe for observed coastal records, evaluated on future gauge levels."""
import argparse
import csv
from datetime import datetime
import json
from pathlib import Path

import numpy as np


def probe(root):
    result = {}
    for name in ["boston", "newport"]:
        times = []
        heights = []
        start = datetime(2021, 1, 1)
        with (root / f"{name}.csv").open() as src:
            rows = csv.DictReader(src, skipinitialspace=True)
            for r in rows:
                if r["Water Level"].strip():
                    t = datetime.fromisoformat(r["Date Time"])
                    times.append((t - start).total_seconds() / 3600)
                    heights.append(float(r["Water Level"]))
        t, y = np.asarray(times), np.asarray(heights)
        # Predetermined astronomical periods in hours; train Jan–Mar,
        # evaluate Apr–Jun relative to the same station's datum.
        phase = 2 * np.pi * t[:, None] / np.array([12.4206, 12., 23.9345, 25.8193])
        x = np.column_stack([np.ones_like(t), np.sin(phase), np.cos(phase)])
        train = t < 90 * 24
        test = (t >= 90 * 24) & (t < 181 * 24)
        coeff = np.linalg.lstsq(x[train], y[train], rcond=None)[0]
        rmse = lambda error: round(float(np.sqrt((error**2).mean())), 4)
        result[name] = {"valid_hours": len(t), "test_hours": int(test.sum()),
                        "train_mean_rmse_m": rmse(y[test] - y[train].mean()),
                        "harmonic_rmse_m": rmse(y[test] - x[test] @ coeff)}
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("data", type=Path)
    print(json.dumps(probe(parser.parse_args().data), indent=2))
