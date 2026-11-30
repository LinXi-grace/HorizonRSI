from pathlib import Path
import csv
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from _verified_sources import build


def prepare(inputs, dest):
    with inputs["labels.csv"].open() as labels, inputs["abide.csv"].open() as values:
        annotations = list(csv.DictReader(labels))
        by_id = {r["subject_id"]: r for r in annotations}
        assert len(by_id) == len(annotations)
        reader = csv.DictReader(values)
        cov = ["site", "rater_1", "rater_2", "rater_3"]
        metrics = [col for col in reader.fieldnames if col != "subject_id"]
        seen = set()
        with (dest / "anatomical_quality.csv").open("w", newline="") as handle:
            writer = csv.DictWriter(handle, fieldnames=["scan"] + cov + metrics, lineterminator="\n")
            writer.writeheader()
            for i, values in enumerate(reader, 1):
                subject = values.pop("subject_id")
                assert subject not in seen
                seen.add(subject)
                if subject not in by_id:
                    continue
                writer.writerow(dict(scan=i, **{k: by_id[subject][k] for k in cov}, **values))


if __name__ == "__main__":
    build(__file__, prepare)
