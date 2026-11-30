"""Run one independent exp02 cell, or inspect the protocol without model access."""
import argparse
import json
import os
import platform
import random
import stat
from decimal import Decimal
from pathlib import Path
from urllib.parse import urlsplit

from .adapter import HARBOR_VERSION, TBS_COMMIT
from .domain_experience import (ARMS, EVAL_HOURS, SPEC, checked_handoff, digest,
                                domain_spec, file_digest, freeze, grid, plan,
                                prepare_pack, tasks, verify_pack, write_json)

USAGE = ("actual_seconds", "input_tokens", "output_tokens", "cached_tokens", "api_calls",
         "tool_calls", "cost_usd", "cost_usd_upper_bound")


def brief(record):
    keys = (*USAGE, "run_id", "rewards", "score", "termination", "deliverable_status",
            "reported_model_ids", "system_fingerprints", "reported_model_matches_request",
            "reported_model_matches_declared_version", "observed_model_or_fingerprint_drift",
            "trial_cap_usd", "timing", "provider_bound_violation", "successful_api_calls",
            "provider_http_status_counts", "last_provider_http_status", "inflight_api_calls_at_close")
    return {key: record.get(key) for key in keys}


def protocol_digest():
    import horizonrsi
    files = sorted(Path(horizonrsi.__file__).parent.glob("*.py"))
    files += [SPEC / "protocol.json"]
    return digest({p.name: file_digest(p) for p in files})


def stage_model(model, allocated_seconds):
    # The configured cap is for one E-hour evaluation. Equal total time gets
    # an equal sum of ceilings, including the single-session direct control.
    return {**model, "trial_cap_usd": str(Decimal(str(model["trial_cap_usd"])) *
                                         allocated_seconds / (EVAL_HOURS * 3600))}


def sum_usage(stages):
    return {key: (sum(s[key] for s in stages) if all(s.get(key) is not None for s in stages) else None)
            for key in USAGE}


def stage_issues(stage):
    issues = set()
    if stage.get("termination") == "infrastructure_error" or stage.get("successful_api_calls") == 0:
        issues.add("infrastructure")
    last = stage.get("last_provider_http_status")
    if last and last >= 400 and stage.get("termination") == "agent_error":
        issues.add("provider_failure")
    if stage.get("observed_model_or_fingerprint_drift") or (
        stage.get("reported_model_matches_request") is False and
        stage.get("reported_model_matches_declared_version") is False
    ):
        issues.add("model_identity")
    if stage.get("provider_bound_violation"):
        issues.add("provider_bound_violation")
    return issues


def compatibility(stages):
    problems = set()
    for stage in stages:
        problems.update(stage_issues(stage))
    for key in ("reported_model_ids", "system_fingerprints"):
        observed = set().union(*(set(stage.get(key) or []) for stage in stages))
        if len(observed) > 1:
            problems.add("different_" + key)
    return sorted(problems)


def run_cell(row, *, output, resources, checkout, model, backend, tools_dir=None,
             authorize_paid=False, fixture=None):
    from .domain_runtime import run_practice, run_target, validate
    if row != plan(row["task"], row["arm"], row["hours"], row["repeat"]):
        raise ValueError("Cell does not agree with the frozen design")
    if fixture is None and not authorize_paid:
        raise ValueError("A model experiment requires --authorize-paid")
    if validate(model, authorize_paid) != (fixture is not None):
        raise ValueError("Synthetic acceptance and scientific model identities must remain separate")
    if fixture is not None:
        if authorize_paid or urlsplit(model["base_url"]).hostname not in ("localhost", "127.0.0.1"):
            raise ValueError("Shortened acceptance trials require an isolated loopback fixture")
        if not 1 <= fixture <= 300:
            raise ValueError("Invalid acceptance wall clock")
    task = row["task"]
    host_controls = {"arch": platform.machine(), "kernel": platform.release()}
    if backend == "bwrap-diagnostic":
        roots_setting = os.environ.get("HORIZONRSI_GUEST_ROOTS")
        if not roots_setting:
            raise ValueError("Set HORIZONRSI_GUEST_ROOTS before starting an offline trial")
        roots = Path(roots_setting)
        required = [roots/task/"agent", roots/task/"verifier"]
        if row["prior_seconds"]:
            required.append(roots/"domain-lab"/"agent")
        if any(not p.is_dir() for p in required):
            raise ValueError("The selected target and study arm require prepared Linux guest roots")
        cpuinfo = Path("/proc/cpuinfo").read_text()
        host_controls["cpu"] = next((line.partition(":")[2].strip() for line in cpuinfo.splitlines()
                                     if line.startswith("model name")), None)
    domain = domain_spec(task)
    locks = json.loads((SPEC / "resource-lock.json").read_text())["domains"]
    pack_lock = digest(locks[task])
    resource_root = resources / task
    if row["prior_seconds"]:
        verify_pack(task, resource_root)
    from .adapter import resolve_task
    original = resolve_task(checkout.resolve(), task)
    target_inputs = {str(p.relative_to(original)): file_digest(p) for p in sorted((original / "tests").rglob("*")) if p.is_file()}
    if not target_inputs:
        raise ValueError("Original target verifier missing")
    controls = {"protocol": protocol_digest(), "harbor": HARBOR_VERSION, "tbs": TBS_COMMIT,
                "verifier": digest(target_inputs), "hardware_backend": backend, "host_class": host_controls, "domain_lock": pack_lock,
                "model_config": digest(model), "model_id": model["model_id"], "version": model["model_version"],
                "agent_tools": {p.name: file_digest(p) for p in sorted(tools_dir.glob("*.deb"))} if tools_dir else {},
                "eval_hours": EVAL_HOURS, "acceptance_seconds_per_unit": fixture}
    experiment = "synthetic_acceptance" if fixture else "scientific_trial"
    cell_id = digest({"controls": controls, "design": row, "kind": experiment})
    output.mkdir(parents=True, mode=0o700, exist_ok=True)
    if output.is_symlink() or stat.S_IMODE(output.stat().st_mode) & 0o077:
        raise ValueError("Use a private POSIX output directory (0700) for traces and experience")
    folder = output / cell_id
    folder.mkdir(mode=0o700)
    rec = {"experiment": "exp02_domain_experience", "kind": experiment, "cell_id": cell_id,
           "design": row, "controls": controls, "stages": {}, "status": "started"}
    path = folder / "cell.json"
    write_json(path, rec)
    def seconds(allocated):
        if fixture is None:
            return allocated
        return max(1, round(allocated * fixture / (EVAL_HOURS * 3600)))
    try:
        source = folder / "empty"
        source.mkdir()
        if row["prior_seconds"]:
            rec["stage_attempted"] = "prior"
            write_json(path, rec)
            n = row["prior_seconds"]
            prior = run_practice(folder=folder / "prior", resources=resource_root, scope=domain["scope"],
                                 reading_only=row["arm"] == "reading", seconds=seconds(n),
                                 model=stage_model(model, n), backend=backend, tools_dir=tools_dir,
                                 authorize_paid=authorize_paid)
            rec["stages"]["prior"] = brief(prior)
            write_json(path, rec)
            if stage_issues(prior) or not prior.get("timing", {}).get("collection_boundary_ok"):
                raise RuntimeError("Prior stage did not establish a valid collection boundary")
            expected = {}
            sections = ("literature", "data") if row["arm"] == "practice" else ("literature",)
            for section in sections:
                expected[section] = {p.split("/", 1)[1]: info["sha256"] for p, info in locks[task]["files"].items()
                                     if p.startswith(section + "/")}
            if prior.get("staged_resources") != expected:
                raise ValueError("Staged experience resources disagree with the frozen domain")
            source = folder / "prior" / "handoff"
        snapshot = folder / "frozen"
        rec["snapshot_sha256"] = freeze(source, snapshot, {"cell_id": cell_id, "source": row["arm"],
                                                          "resource_lock": pack_lock})
        rec["status"] = "frozen"
        write_json(path, rec)
        files = checked_handoff(snapshot, rec["snapshot_sha256"])
        n = row["target_seconds"]
        rec["stage_attempted"] = "target"
        write_json(path, rec)
        target = run_target(folder=folder / "target", checkout=checkout, task_id=task, handoff=files,
                            seconds=seconds(n), model=stage_model(model, n), backend=backend,
                            tools_dir=tools_dir, authorize_paid=authorize_paid)
        rec["stages"]["target"] = brief(target)
        received = {p:info["sha256"] for p,info in json.loads((snapshot / "manifest.json").read_text())["files"].items()}
        if target.get("received_handoff") != received:
            raise ValueError("Evaluation received a different frozen state")
        rec["status"] = "scored" if target.get("score") is not None else "unscored"
        checked_handoff(snapshot, rec["snapshot_sha256"])
    except BaseException as exc:
        rec.update(status="failed", error_type=type(exc).__name__)
        raise
    finally:
        # The stage runner persists a receipt even when validation or grading
        # fails. Include its consumption and preserve missing billing data.
        for name in ("prior", "target"):
            stage_receipt = folder / name / "record.json"
            if stage_receipt.is_file():
                rec["stages"][name] = brief(json.loads(stage_receipt.read_text()))
        observed = list(rec["stages"].values())
        missing = rec.get("stage_attempted") not in rec["stages"]
        rec["usage_coverage"] = "incomplete" if missing else "all_attempted_stages"
        rec["usage"] = sum_usage(observed + ([{}] if missing else []))
        rec["control_issues"] = compatibility(observed)
        if rec["control_issues"] and rec["status"] == "scored":
            rec["status"] = "invalid_control"
        write_json(path, rec)
    return path


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    g = sub.add_parser("grid")
    g.add_argument("--pilot", action="store_true")
    g.add_argument("--seed", type=int, default=1701, help="Reproducible shuffled schedule")
    g.add_argument("--repeats", type=int, default=1)
    for name in ("prepare", "verify", "run"):
        p = sub.add_parser(name)
        p.add_argument("--task", choices=tasks(), required=True)
        p.add_argument("--resources", type=Path, default=Path(".runtime/exp02_resources"))
    p.add_argument("--arm", choices=ARMS, required=True)
    p.add_argument("--hours", type=int, required=True)
    p.add_argument("--repeat", type=int, default=1)
    p.add_argument("--output", type=Path, default=Path.home()/".local"/"state"/"horizonrsi"/"exp02")
    p.add_argument("--checkout", type=Path, default=Path(".upstream/terminal-bench-science"))
    p.add_argument("--backend", choices=("bwrap-diagnostic", "offline-docker"), default="bwrap-diagnostic")
    p.add_argument("--model-config", type=Path, required=True)
    p.add_argument("--tools-dir", type=Path)
    p.add_argument("--authorize-paid", action="store_true")
    a = parser.parse_args()
    if a.command == "grid":
        schedule = list(grid(a.pilot, a.repeats))
        random.Random(a.seed).shuffle(schedule)
        print(json.dumps(schedule, indent=2))
    elif a.command in ("prepare", "verify"):
        op = prepare_pack if a.command == "prepare" else verify_pack
        print(op(a.task, a.resources.resolve() / a.task))
    else:
        print(run_cell(plan(a.task, a.arm, a.hours, a.repeat), output=a.output.resolve(),
                       resources=a.resources.resolve(), checkout=a.checkout.resolve(),
                       model=json.loads(a.model_config.read_text()), backend=a.backend,
                       tools_dir=a.tools_dir.resolve() if a.tools_dir else None, authorize_paid=a.authorize_paid))


if __name__ == "__main__":
    main()
