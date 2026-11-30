"""Report paired target-score contrasts by domain, allocated hours and shared settings."""
import argparse
import json
import statistics
from collections import defaultdict
from pathlib import Path


def observed_compatibility(stages):
    for field in ("reported_model_ids", "system_fingerprints"):
        values = set().union(*(set(stage.get(field) or []) for stage in stages))
        if len(values) > 1:
            return "different_" + field
    return None


def summarize(records):
    cells = {}
    excluded = defaultdict(int)
    for rec in records:
        if rec.get("kind") != "scientific_trial":
            excluded["non_scientific"] += 1
            continue
        row = rec["design"]
        controls = json.dumps(rec["controls"], separators=(",", ":"), sort_keys=True)
        key = (row["task"], controls, row["repeat"], row["hours"], row["arm"])
        if key in cells:
            raise ValueError("Duplicate independent cell. Reconcile attempts before analysis.")
        cells[key] = rec
        if rec["status"] != "scored":
            excluded["unscored"] += 1
    contrasts = defaultdict(list)
    comparisons = []
    blocks = {(t, c, n, b) for t, c, n, b, arm in cells if b}
    for task, control, repeat, hours in sorted(blocks):
        for left, right in (("practice", "reading"), ("practice", "cold"),
                            ("reading", "cold"), ("practice", "direct")):
            pair = []
            observed = []
            for arm in (left, right):
                rec = cells.get((task, control, repeat, 0 if arm == "cold" else hours, arm))
                target = (rec or {}).get("stages", {}).get("target", {})
                if rec:
                    observed.extend(rec["stages"].values())
                pair.append(target.get("score") if rec and rec["status"] == "scored" else None)
            mismatch = observed_compatibility(observed)
            delta = pair[0] - pair[1] if None not in pair and not mismatch else None
            label = f"{left}_minus_{right}"
            values = contrasts[task, control, hours, label]
            if delta is not None:
                values.append(delta)
            comparisons.append(dict(task=task, controls=json.loads(control), repeat=repeat, hours=hours,
                                    comparison=label, left_score=pair[0], right_score=pair[1], difference=delta, control_issue=mismatch,
                                    fully_reported_fingerprints=bool(observed) and all(x.get("system_fingerprints") for x in observed)))
    summary = [dict(task=task, controls=json.loads(c), hours=b, comparison=label, paired_repeats=len(v),
                    mean_difference=statistics.mean(v) if v else None)
               for (task, c, b, label), v in sorted(contrasts.items())]
    usage = [{"design": r["design"], "cell_id": r["cell_id"], "status": r["status"], "usage": r.get("usage"),
              "stages": {stage: {k:s.get(k) for k in ("actual_seconds", "api_calls", "input_tokens",
                "output_tokens", "cost_usd", "score", "termination")} for stage,s in r["stages"].items()}}
             for r in cells.values()]
    return {"registered_receipts":len(cells), "excluded":dict(excluded),
            "cell_outcomes":usage, "paired_comparisons":comparisons, "by_task_and_budget":summary}


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("root", type=Path)
    args = p.parse_args()
    records = (json.loads(f.read_text()) for f in sorted(args.root.glob("*/cell.json")))
    print(json.dumps(summarize(records), indent=2, allow_nan=False))
