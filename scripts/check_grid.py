"""Build the sixty task variants, verify source graders and check prompt equality."""
import hashlib
import json
import re
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from horizonrsi.adapter import BUDGETS, CONDITIONS, ITERATION_PROMPT, TBS_COMMIT, prepare, resolve_task


def run():
    folder = ROOT / "experiments/exp01_scaling"
    selected = json.loads((folder / "selection.json").read_text())["formal"]
    verification = []
    for task in selected:
        source = resolve_task(ROOT / ".upstream/terminal-bench-science", task)
        originals = {f.relative_to(source): hashlib.sha256(f.read_bytes()).digest()
                     for f in (source / "tests").rglob("*") if f.is_file()}
        for hours in BUDGETS:
            prompts = {}
            for condition in CONDITIONS:
                with tempfile.TemporaryDirectory() as tmp:
                    dest = Path(tmp) / "task"
                    cfg = prepare(source, dest, 3600*hours, condition, static_network=True)
                    text = (dest / "instruction.md").read_text()
                    if cfg["environment"]["network_mode"] != "no-network" or cfg["verifier"]["environment"]["network_mode"] != "no-network":
                        raise ValueError(f"Offline environment mismatch for {task}")
                    if str(hours*3600) not in text or cfg["agent"]["timeout_sec"] != hours*3600:
                        raise ValueError(f"Prompt/timeout mismatch for {task}")
                    if hours != 8 and re.search(r"\b28,?800[- ]second", text, re.I):
                        raise ValueError(f"Stale default clock in {task}")
                    if (ITERATION_PROMPT in text) != (condition == "horizonrsi"):
                        raise ValueError(f"Incorrect guidance for {task}")
                    for rel, sha in originals.items():
                        if hashlib.sha256((dest / rel).read_bytes()).digest() != sha:
                            raise ValueError(f"Grader changed: {task}, {rel}")
                    prompts[condition] = text
            if prompts["horizonrsi"].removesuffix(ITERATION_PROMPT+"\n").rstrip() != prompts["native"].rstrip():
                raise ValueError(f"Additional experimental difference within {task}")
        verification.append(dict(task_id=task, budget_condition_cells=len(BUDGETS)*len(CONDITIONS),
                                 verified_grader_files=len(originals)))
    result = dict(benchmark_commit=TBS_COMMIT, budgets=list(BUDGETS), conditions=list(CONDITIONS),
                  prepared_cells=sum(t["budget_condition_cells"] for t in verification),
                  tasks=verification, paid_trials=0)
    (ROOT / "results/grid_preflight.json").write_text(json.dumps(result, indent=2)+"\n")
    print(f"Passed {result['prepared_cells']} task variants.")


if __name__ == "__main__":
    run()
