"""Curator-only smoke test for independent survey data; outside participant resources."""
import argparse
import io
import json
from pathlib import Path
import tarfile

import numpy as np
def rank(values):
    _, inv, counts = np.unique(values, return_inverse=True, return_counts=True)
    return (np.cumsum(counts) - (counts - 1) / 2)[inv]



def design(time, period):
    phase = 2 * np.pi * np.remainder(time / period, 1.0)
    return np.column_stack([np.ones(len(time)), np.sin(phase), np.cos(phase),
                            np.sin(2 * phase), np.cos(2 * phase)])


def phase_prediction(time, mag, err, period):
    cut = int(len(time) * 0.65)
    x = design(time, period)
    beta = np.linalg.lstsq(x[:cut] / err[:cut, None], mag[:cut] / err[:cut], rcond=None)[0]
    return float(np.mean(np.abs(x[cut:] @ beta - mag[cut:])))


def check(root):
    data = root / "data"
    catalog = {}
    correlations = {}
    for mode, file in [("F", "cepF.dat"), ("1O", "cep1O.dat")]:
        rows = [line.split() for line in (data / file).read_text().splitlines() if line.strip()]
        # Some rows have missing passband fields. Fixed-width period and I values follow the survey schema.
        pairs = []
        objects = []
        for line in (data / file).read_text().splitlines():
            try:
                mean_i, period = float(line[19:25]), float(line[33:44])
            except ValueError:
                continue
            if period > 0 and 0 < mean_i < 40:
                pairs.append((period, mean_i))
                objects.append((line[:17].strip(), period))
        correlations[mode] = dict(catalog_rows=len(rows), usable=len(pairs),
                                  spearman_period_mean_i=float(np.corrcoef([rank(v) for v in zip(*pairs)])[0, 1]))
        # Sample by catalogue position, independently of any measured outcome.
        sample = [objects[i] for i in np.linspace(0, len(objects)-1, 24, dtype=int)]
        catalog.update(sample)
    measurements = []
    n_i = n_v = 0
    rng = np.random.default_rng(117)
    with tarfile.open(data / "phot.tar.gz", "r|gz") as archive:
        for item in archive:
            if not item.isfile():
                continue
            file = Path(item.name)
            n_i += int(file.parent.name == "I")
            n_v += int(file.parent.name == "V")
            if file.parent.name != "I" or file.stem not in catalog:
                continue
            points = np.loadtxt(io.BytesIO(archive.extractfile(item).read()), ndmin=2)
            points = points[np.isfinite(points).all(axis=1) & (points[:, 2] > 0)]
            if len(points) < 60:
                continue
            t, y, e = points[np.argsort(points[:, 0])].T
            split = int(len(t) * 0.65)
            baseline = np.mean(np.abs(y[split:] - np.median(y[:split])))
            correct = phase_prediction(t, y, e, catalog[file.stem])
            # Negative control: break the phase–magnitude relation within each time block.
            shuffle = np.r_[rng.permutation(split), rng.permutation(len(t) - split) + split]
            control = phase_prediction(t[shuffle], y, e, catalog[file.stem])
            measurements.append((baseline, correct, control))
    errors = np.array(measurements)
    assert min(n_i, n_v) > 4000 and len(errors) >= 30
    assert all(v["spearman_period_mean_i"] < -0.75 for v in correlations.values())
    constant, periodic, shuffled = np.median(errors, axis=0)
    assert periodic < 0.75 * constant and periodic < 0.75 * shuffled
    return dict(kind="independent-data integrity and scientific affordance check",
                photometry_files={"I": n_i, "V": n_v}, catalog=correlations,
                chronological_predictions=dict(eligible_stars=len(errors), selected_stars=48,
                    split_fraction=0.65, error="median across stars of held-out mean absolute magnitude error",
                    constant=float(constant), catalogue_period=float(periodic), shuffled_times=float(shuffled)))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("resources", type=Path)
    print(json.dumps(check(parser.parse_args().resources), indent=2))
