"""Describe independent runs with native endpoint scores. See docs/protocol.md."""
import argparse
import csv
import json
import math
from collections import defaultdict
from pathlib import Path
from statistics import mean


def observed(value):
    return isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value)


def average(rows, key):
    vals = [r[key] for r in rows if observed(r.get(key))]
    return mean(vals) if vals else None


def table(path, fields, rows):
    with path.open("w", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=fields, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(rows)


def prepare(paths, metadata, kind):
    runs = []
    keys = set()
    controls_by_task = {}
    for path in paths:
        row = json.loads(path.read_text())
        if row.get("run_kind") != kind:
            continue
        for k in ("control_digest", "task_id", "condition", "repeat", "budget_seconds"):
            if row.get(k) is None:
                raise ValueError(f"Missing {k} in {path}")
        if row["budget_seconds"] <= 0:
            raise ValueError(f"Invalid time budget in {path}")
        row["study_digest"] = row.get("study_digest") or row["control_digest"]
        task_cell = (row["study_digest"], row["task_id"])
        if controls_by_task.setdefault(task_cell, row["control_digest"]) != row["control_digest"]:
            raise ValueError(f"Control configuration changed within a task: {task_cell}")
        key = tuple(row[k] for k in ("study_digest", "task_id", "condition", "repeat", "budget_seconds"))
        if key in keys:
            raise ValueError(f"Duplicate experimental cell {key}. Select the intended attempt explicitly.")
        keys.add(key)
        info = metadata.get(row["task_id"], {})
        for field in ("domain", "task_type"):
            row[field] = row.get(field) or info.get(field) or "unknown"
        row["budget_hours"] = row["budget_seconds"] / 3600
        elapsed = row.get("actual_seconds")
        row["actual_hours"] = elapsed / 3600 if observed(elapsed) else None
        row["utilization"] = elapsed / row["budget_seconds"] if observed(elapsed) else None
        row["early"] = (int(elapsed < row["budget_seconds"]) if row.get("termination") == "normal"
                        and observed(elapsed) else (None if not observed(elapsed) or
                        row.get("termination") == "infrastructure_error" else 0))
        tok = [row.get(k) for k in ("input_tokens", "output_tokens")]
        row["total_tokens"] = sum(tok) if all(observed(t) for t in tok) else None
        runs.append(row)
    return runs


def summarize(runs, fields):
    groups = defaultdict(list)
    for row in runs:
        groups[tuple(row[f] for f in fields)].append(row)
    result = []
    for key, rows in sorted(groups.items()):
        by_task = defaultdict(list)
        for row in rows:
            by_task[row["task_id"]].append(row)
        scores = [average(v, "score") for v in by_task.values()]
        valid = [v for v in scores if v is not None]
        result.append({**dict(zip(fields, key)), "runs": len(rows), "tasks": len(by_task),
                       "tasks_scored": len(valid), "runs_scored": sum(observed(r.get("score")) for r in rows),
                       "mean_score": mean(valid) if valid else None,
                       "mean_utilization": average(rows, "utilization"), "early_rate": average(rows, "early"),
                       "runs_with_stop_observed": sum(r["early"] is not None for r in rows)})
    return result


def plot(runs, dest):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    fig, axes = plt.subplots(2, 3, figsize=(13, 7), layout="constrained")
    xy = [("budget_hours", "score", "Allocated hours", "Mean endpoint score"),
          ("actual_hours", "score", "Actual hours", "Endpoint score"),
          ("total_tokens", "score", "Total tokens", "Endpoint score"),
          ("cost_usd", "score", "API cost (USD)", "Endpoint score"),
          ("budget_hours", "utilization", "Allocated hours", "Fraction used"),
          ("budget_hours", "early", "Allocated hours", "Early completion rate")]
    if not any(observed(r.get("cost_usd")) for r in runs):
        xy[3] = ("cost_usd_upper_bound", "score", "API cost upper bound (USD)", "Endpoint score")
    for ax, (x, y, xlabel, ylabel) in zip(axes.flat, xy):
        for cond, color in (("native", "#377a99"), ("horizonrsi", "#a74830")):
            subset = [r for r in runs if r["condition"] == cond and observed(r.get(x)) and observed(r.get(y))]
            if not subset:
                continue
            if x == "budget_hours":
                summary = summarize(subset, [x])
                col = {"score": "mean_score", "utilization": "mean_utilization", "early": "early_rate"}[y]
                ax.plot([s[x] for s in summary], [s[col] for s in summary], "o-", color=color, label=cond)
            else:
                ax.scatter([r[x] for r in subset], [r[y] for r in subset], s=20, alpha=0.7, color=color, label=cond)
        ax.set(xlabel=xlabel, ylabel=ylabel)
        if ax.has_data():
            ax.legend(fontsize=8)
        else:
            ax.text(0.5, 0.5, "No observed values", ha="center", transform=ax.transAxes)
    fig.savefig(dest / "scaling.png", dpi=160)
    plt.close(fig)
    fig, ax = plt.subplots(layout="constrained")
    for r in runs:
        points = [(p["elapsed_seconds"]/3600, p["prompt_tokens"]) for p in (r.get("context_samples") or [])
                  if observed(p.get("elapsed_seconds")) and observed(p.get("prompt_tokens"))]
        if points:
            xx, yy = zip(*points)
            ax.plot(xx, yy, alpha=.6, color="#377a99" if r["condition"] == "native" else "#a74830")
    if not ax.has_data():
        ax.text(.5, .5, "Context telemetry unavailable", ha="center", transform=ax.transAxes)
    ax.set(xlabel="Elapsed hours", ylabel="Observed prompt tokens per request")
    fig.savefig(dest / "context.png", dpi=160)
    plt.close(fig)


def main():
    parser = argparse.ArgumentParser(__doc__)
    parser.add_argument("runs", type=Path)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--metadata", type=Path, help="Optional CSV with task_id, domain, task_type")
    parser.add_argument("--kind", choices=["experiment", "smoke", "nop", "oracle"], default="experiment")
    parser.add_argument("--plots", action="store_true")
    args = parser.parse_args()
    metadata = {}
    if args.metadata:
        with args.metadata.open() as stream:
            metadata = {r["task_id"]: r for r in csv.DictReader(stream)}
    runs = prepare(sorted(args.runs.rglob("record.json")), metadata, args.kind)
    if not runs:
        parser.exit(1, f"No {args.kind} records in {args.runs}.\n")
    by_control = defaultdict(list)
    for r in runs:
        by_control[r["study_digest"]].append(r)
    for i, (control, rows) in enumerate(sorted(by_control.items()), 1):
        dest = args.out / f"control-{i}"
        dest.mkdir(parents=True, exist_ok=True)
        (dest / "control.txt").write_text(control + "\n")
        fields = ["run_id", "control_digest", "task_id", "domain", "task_type", "condition", "repeat", "budget_hours", "actual_hours",
                  "score", "total_tokens", "cost_usd", "cost_usd_upper_bound", "utilization", "early", "termination", "context_compactions"]
        table(dest / "runs.csv", fields, rows)
        for level in (None, "task_id", "domain", "task_type"):
            groups = ["condition", "budget_hours"] + ([level] if level else [])
            summary = summarize(rows, groups)
            table(dest / f"by_{level or 'budget'}.csv", summary[0].keys(), summary)
        grouped = summarize(rows, ["task_id", "condition", "budget_hours"])
        scores = {(g["task_id"],g["condition"],g["budget_hours"]):g["mean_score"] for g in grouped}
        contrasts = []
        for task in sorted({r["task_id"] for r in rows}):
            for hours in sorted({r["budget_hours"] for r in rows} - {2}):
                vals = [scores.get((task, c, h)) for c,h in (("horizonrsi",hours),("horizonrsi",2),("native",hours),("native",2))]
                effect = (vals[0]-vals[1])-(vals[2]-vals[3]) if all(observed(v) for v in vals) else None
                contrasts.append(dict(task_id=task, budget_hours=hours, interaction_vs_2h=effect))
        table(dest / "interaction.csv", ["task_id","budget_hours","interaction_vs_2h"], contrasts)
        if args.plots:
            plot(rows, dest)
    print(f"{len(runs)} {args.kind} records across {len(by_control)} control configurations.")


if __name__ == "__main__":
    main()
