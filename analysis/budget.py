"""Scenario estimates using locally measured rates from a previous science harness."""
import argparse
from dataclasses import dataclass
from math import isfinite

# Prior, unrelated DeepSeek Q and QM runs. Wall time is active research time.
@dataclass(frozen=True)
class Prior:
    seconds: float
    uncached: int
    cached: int
    output: int


PRIORS = (Prior(39093.45, 19361981, 15983872, 596478),
          Prior(42100.97, 16873944, 15536640, 447844))
SCALES = (("pilot 2h", 3, (2,), 1), ("pilot 2h and 8h", 3, (2, 8), 1),
          ("full grid x1", 6, (2, 4, 8, 16, 24), 1),
          ("full grid x3", 6, (2, 4, 8, 16, 24), 3))


def main():
    p = argparse.ArgumentParser(__doc__)
    p.add_argument("--uncached", type=float, default=1., help="USD per million uncached input tokens")
    p.add_argument("--cached", type=float, default=.1, help="USD per million cached input tokens")
    p.add_argument("--output", type=float, default=2., help="USD per million output tokens")
    p.add_argument("--utilization", type=float, default=1., help="Active fraction of allocated hours")
    a = p.parse_args()
    if not 0 <= a.utilization <= 1 or not all(isfinite(f) and f >= 0 for f in (a.uncached, a.cached, a.output)):
        p.error("Expected nonnegative finite prices and utilization in [0,1].")
    print("| Design | Trials | Allocated hours | Total tokens, millions | API USD |")
    print("|---|---:|---:|---:|---:|")
    for name, tasks, budgets, repeats in SCALES:
        count = tasks*2*repeats
        hours = count * sum(budgets)
        tokens, cost = [], []
        for r in PRIORS:
            mult = hours * a.utilization * 3600 / r.seconds / 1_000_000
            tokens.append(mult * (r.uncached + r.cached + r.output))
            cost.append(mult * (r.uncached*a.uncached + r.cached*a.cached + r.output*a.output))
        print(f"| {name} | {count*len(budgets)} | {hours} | {min(tokens):,.1f}–{max(tokens):,.1f} | {min(cost):,.2f}–{max(cost):,.2f} |")


if __name__ == "__main__":
    main()
