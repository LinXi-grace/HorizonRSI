"""Render the public pilot tables using only Python's standard library."""
import json
from pathlib import Path
from statistics import mean

ROOT = Path(__file__).resolve().parents[1] / "results" / "pilot"


def render():
    runs = json.loads((ROOT / "tbs.json").read_text())
    ecg = json.loads((ROOT / "ecg.json").read_text())
    print("# Pilot results\n")
    print("Original TBS reward (passed / total verifier checks in parentheses). "
          "Columns give the exploration and solve time limits. One run per cell.\n")
    print("| Task | 0 + 2 h | 0 + 4 h | 0 + 8 h | 4 + 8 h |")
    print("|---|---:|---:|---:|---:|")
    for task in sorted({row["task"] for row in runs}):
        group = sorted((r for r in runs if r["task"] == task),
                       key=lambda r: (r["practice_hours"], r["solve_hours"]))
        assert [(r["practice_hours"], r["solve_hours"]) for r in group] == [(0, 2), (0, 4), (0, 8), (4, 8)]
        cells = [f"{r['reward']:g} ({r['passed']}/{r['passed'] + r['failed']})" for r in group]
        print("|", task, "|", " | ".join(cells), "|")
    print("\n## ECG accuracy\n\n| Task | Euclidean 1-NN | Cold | Exploration chain |\n|---|---:|---:|---:|")
    for task in ("ECG200", "TwoLeadECG", "ECGFiveDays"):
        cells = []
        for condition in ("cold", "chain"):
            row, = [r for r in ecg["runs"] if r["task"] == task and r["condition"] == condition]
            cells.append(f"{row['correct'] / row['total']:.2%} ({row['correct']}/{row['total']})")
        print("|", task, "|", f"{ecg['datasets'][task]['euclidean_1nn']:.2%}", "|", " | ".join(cells), "|")
    print("\n### TwoLeadECG fixed-handoff repeats\n\n| Handoff | Run 1 | Run 2 | Run 3 | Mean |\n|---|---:|---:|---:|---:|")
    for arm in ("empty", "experience"):
        group = sorted((r for r in ecg["runs"] if r["condition"].startswith(arm + "-")), key=lambda r: r["condition"])
        scores = [r["correct"] / r["total"] for r in group]
        assert len(scores) == 3
        print("|", arm, "|", " | ".join(f"{x:.2%}" for x in [*scores, mean(scores)]), "|")
    print("\n### Saved predictions from experience repeat 3\n\n"
          "Retrospective test-set audit on 1,139 traces. Identical submitted predictions may have multiple names.\n\n"
          "| Candidate | Correct | Identical to submission |\n|---|---:|---|")
    for name, row in ecg["candidate_audit"].items():
        print(f"| {name} | {row['correct']} | {row['matches_submission']} |")


if __name__ == "__main__":
    render()
