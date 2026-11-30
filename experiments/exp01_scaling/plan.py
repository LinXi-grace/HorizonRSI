"""Emit the assigned trial order without starting agents or allocating resources."""
import argparse
import hashlib
import json
from pathlib import Path
import random

ROOT = Path(__file__).resolve().parent


def make_plan(selection, stage, budgets, repeats, seed):
    if not budgets or len(set(budgets)) != len(budgets) or not set(budgets) <= {2, 4, 8, 16, 24}:
        raise ValueError("Use unique choices from the prefixed formal time grid.")
    if repeats < 1:
        raise ValueError("Repeat count must be positive.")
    tasks = selection[stage]
    if not tasks or len(tasks) != len(set(tasks)):
        raise ValueError("Empty task selection or duplicate task IDs.")
    rng = random.Random(seed)
    all_trials = []
    for repeat in range(1, repeats + 1):
        block = [dict(task=task, hours=hours, condition=c, repeat=repeat)
                 for task in tasks for hours in budgets for c in ("native", "horizonrsi")]
        rng.shuffle(block)
        all_trials.extend(block)
    return all_trials


if __name__ == "__main__":
    parser = argparse.ArgumentParser(__doc__)
    parser.add_argument("--selection", type=Path, default=ROOT / "selection.json")
    parser.add_argument("--stage", choices=["pilot", "formal"], default="formal")
    parser.add_argument("--hours", type=int, nargs="+", default=[2, 4, 8, 16, 24])
    parser.add_argument("--repeats", type=int, default=1)
    parser.add_argument("--seed", type=int, default=20261130)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    data = args.selection.read_bytes()
    result = dict(selection_sha256=hashlib.sha256(data).hexdigest(), seed=args.seed,
                  stage=args.stage, budgets_hours=args.hours, repeats=args.repeats,
                  trials=make_plan(json.loads(data), args.stage, args.hours, args.repeats, args.seed))
    args.out.write_text(json.dumps(result, indent=2) + "\n")
