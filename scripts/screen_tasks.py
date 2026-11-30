"""Export public task metadata. The handbook remains evaluator-side."""
import argparse
import csv
import json
import re
import subprocess
import tomllib
from pathlib import Path

REVIEW = {
    "mri-harmonization": "Matched repeated subjects and scanner hierarchy; the Oracle fits an additive model on public training data.",
    "eeg-erp-recovery": "Timing corrections and participant-level QC require deciding which signals are real; reference reads raw EEG and estimates waveforms.",
    "clinical-metadata-recovery": "Recover specimen identities from independent noisy records; joins, assignment and downstream quality checks have interacting errors.",
    "variable-star-vetting": "Identify class and fundamental period despite aliases; the solver estimates features from the public time series.",
    "iod-mode-separation": "Climate decomposition under nonstationary teleconnections; reference regresses from public fields. Added after first release.",
    "internal-tide-flux": "Harmonic and modal decomposition from sparse time series; solves a public case before tests run submitted code on new deployments.",
}
TASK_TYPE = {
    "iod-mode-separation": "component separation",
    "mri-harmonization": "hierarchical model fitting",
    "eeg-erp-recovery": "physiological signal reconstruction",
    "clinical-metadata-recovery": "metadata linkage and recovery",
    "variable-star-vetting": "time-series classification and estimation",
    "internal-tide-flux": "component separation",
}
REFERENCE_SECTION = r"reference solution|oracle(?: solution)?|reference approach"
def section(body, pattern):
    for heading, content in re.findall(r"^##+ ([^\n]+)\n+([\s\S]*?)(?=^##+ |\Z)", body, re.M):
        if re.search(pattern, heading, re.I):
            sentences = re.split(r"(?<=[.!?])\s+", " ".join(content.split()))
            return sentences[0][:550]
    return ""


def inspect(task, root, commit, release, selected):
    config = tomllib.loads((task / "task.toml").read_text())
    meta, env = config.get("metadata", {}), config.get("environment", {})
    name = task.name
    row = dict(task_id=name, path=str(task.relative_to(root)), domain=task.parts[-3],
               field=task.parts[-2], release_v0_1_name=name in release, commit=commit)
    if name not in selected:
        return dict(row, agent_timeout_s=config.get("agent", {}).get("timeout_sec"),
                    verifier_timeout_s=config.get("verifier", {}).get("timeout_sec"),
                    cpus=env.get("cpus"), gpu=env.get("gpus"), ram_mb=env.get("memory_mb"),
                    storage_mb=env.get("storage_mb"), expert_estimate_h=meta.get("expert_time_estimate_hours"))
    readme = (task / "README.md").read_text(errors="replace") if (task / "README.md").exists() else ""
    info = config.get("task", {})
    solve = (task / "solution/solve.sh").read_text(errors="replace") if (task / "solution/solve.sh").exists() else ""
    commands = [s.strip() for s in solve.splitlines() if s.strip() and not s.lstrip().startswith("#")]
    transfer = any(re.match(r"^(cp |install )", s) for s in commands)
    compute = any(re.match(r"^(?:[A-Z0-9_]+=[^ ]+ )*(python\d?|Rscript|julia|make|cargo|lean|bash|node)(\s|$)", s) for s in commands)
    entry = ("invokes program; inspect data provenance" if compute else
             "installs reference implementation or outputs; time excludes deferred work" if transfer else
             "shell pipeline; inspect manually")
    environment = task / "environment"
    files = [p for p in environment.rglob("*") if p.is_file()]
    data = [p for p in files if p.suffix.lower() not in {".py", ".sh", ".r", ".md", ".toml", ".lock", ".txt"} and p.name != "Dockerfile"]
    docker = (environment / "Dockerfile").read_text(errors="replace") if (environment / "Dockerfile").is_file() else ""
    checks = (task / "tests/test.sh").read_text(errors="replace") if (task / "tests/test.sh").exists() else ""
    binary = re.search(r'echo\s+["\x27]?1(?:\.0)?["\x27]?\s*>', checks) and re.search(r'echo\s+["\x27]?0(?:\.0)?["\x27]?\s*>', checks)
    historical = [s.strip()[:400] for s in readme.splitlines() if re.search(r'(?:Claude|Opus|GPT-|Gemini|DeepSeek|Codex)', s, re.I) and re.search(r'(?:trial|pass|fail|score|hours|minutes)', s, re.I)]
    return dict(row, task_type=TASK_TYPE.get(name,"unclassified"), subfield=meta.get("subfield"), tags=meta.get("tags",info.get("keywords",[])),
        scientific_task=info.get("description"), challenge=section(readme,"difficulty|challenge"),
        artifacts=config.get("artifacts"), oracle_entry=entry, author_reference=section(readme,REFERENCE_SECTION),
        agent_timeout_s=config.get("agent",{}).get("timeout_sec"), verifier_timeout_s=config.get("verifier",{}).get("timeout_sec"),
        verifier_mode=config.get("verifier",{}).get("environment_mode"), verifier_checks=section(readme,"verif|scor|grading"),
        verifier_score="binary shell gate" if binary else "custom reward; inspect native verifier",
        cpus=env.get("cpus"), gpu=env.get("gpus"), ram_mb=env.get("memory_mb"), storage_mb=env.get("storage_mb"),
        network_policy=env.get("network_mode",env.get("allow_internet")), agent_fetch_requirement="unverified",
        env_tree_bytes=sum(p.stat().st_size for p in files), bundled_noncode_bytes=sum(p.stat().st_size for p in data),
        build_acquisition="external URL in recipe; distinguish package/data fetches" if re.search(r'(curl |wget |https?://)',docker) else "recipe + bundled files; base image/packages may need network",
        base_images=[s for s in docker.splitlines() if s.startswith("FROM ")],
        expert_estimate_h=meta.get("expert_time_estimate_hours"),
        model_trial_evidence=historical[:3], historical_agent_seconds=None,
        build_status="unmeasured; see receipts", oracle_wall_s=None, verifier_wall_s=None,
        decision=REVIEW.get(name,"outside first low-cost shortlist; no measured exclusion"),
        evidence_url=f"https://github.com/harbor-framework/terminal-bench-science/tree/{commit}/{task.relative_to(root)}")


def main():
    p=argparse.ArgumentParser(); p.add_argument("--upstream",type=Path,default=Path(".upstream/terminal-bench-science")); p.add_argument("--output",type=Path,default=Path("results")); args=p.parse_args()
    root=args.upstream; out=args.output; out.mkdir(parents=True,exist_ok=True)
    commit=subprocess.check_output(["git","-C",str(root),"rev-parse","HEAD"],text=True).strip()
    release=set(re.findall(r"^- \[([^\]]+)\]",(root/"release-notes-v0.1.0.md").read_text(),re.M))
    selection = Path(__file__).resolve().parents[1] / "experiments/exp01_scaling/selection.json"
    selected = set(json.loads(selection.read_text())["formal"])
    rows=[inspect(f.parent,root,commit,release,selected) for f in sorted((root/"tasks").rglob("task.toml"))]
    if len({r["task_id"] for r in rows})!=len(rows): raise ValueError("Nonunique task")
    (out/"task_metadata.json").write_text(json.dumps(rows,ensure_ascii=False,indent=2)+"\n")
    keys=list(dict.fromkeys(k for row in rows for k in row))
    with (out/"task_metadata.csv").open("w",newline="") as stream:
        w=csv.DictWriter(stream,fieldnames=keys); w.writeheader()
        for row in rows:
            w.writerow({k:json.dumps(v,ensure_ascii=False) if isinstance(v,(list,dict)) else v for k,v in row.items()})
    print(len(rows),"active tasks;",sum(r["release_v0_1_name"] for r in rows),"share a release name")


if __name__=="__main__":
    main()
