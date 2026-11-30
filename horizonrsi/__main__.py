import argparse
import asyncio
import hashlib
import json
import os
import stat
import sys
from urllib.parse import urlsplit
import uuid
from contextlib import nullcontext
from pathlib import Path

from .adapter import BUDGETS, CONDITIONS, HARBOR_VERSION, TBS_COMMIT, prepare, resolve_task, sha
from .budget import Relay
from .trial import dump, execute


def parse():
    p = argparse.ArgumentParser(description="Run an independent HorizonRSI trial")
    sub = p.add_subparsers(dest="cmd", required=True)
    r = sub.add_parser("run")
    r.add_argument("--task", required=True)
    r.add_argument("--hours", type=int, choices=BUDGETS, required=True)
    r.add_argument("--condition", choices=CONDITIONS, required=True)
    r.add_argument("--agent", choices=("nop","oracle","terminus-2"), default="nop")
    r.add_argument("--repeat", type=int, default=1)
    r.add_argument("--checkout", type=Path, default=Path(".upstream/terminal-bench-science"))
    r.add_argument("--backend", choices=("offline-docker","harbor","bwrap-diagnostic"),default="offline-docker")
    r.add_argument("--tools-dir",type=Path,help="Optional pre-staged Debian tmux/asciinema and shared-library packages")
    r.add_argument("--output", type=Path, default=Path("runs"))
    r.add_argument("--model-config", type=Path)
    r.add_argument("--authorize-paid", action="store_true", help="Explicit opt-in to one metered trial")
    return p.parse_args()


def initial(task, domain, config, agent, budget, condition, repeat, uid, conf, digest):
    return dict(experiment_id="exp01_scaling", run_id=uid, task_id=task, benchmark_version=TBS_COMMIT,
                agent=agent, agent_version=HARBOR_VERSION, model_id=conf.get("model_id"), domain=domain,
                task_type=config.get("metadata",{}).get("task_type"), condition=condition,
                budget_seconds=budget, repeat=repeat, control_digest=digest, run_kind=agent if agent in ("oracle","nop") else "experiment",
                declared_artifacts=[a if isinstance(a,str) else a.get("source") for a in config.get("artifacts",[])],
                termination="infrastructure_error", rewards=None, score=None, actual_seconds=None,
                tool_calls=None, api_calls=None, input_tokens=None, output_tokens=None, cached_tokens=None,
                cost_usd=None, context_compactions=None, context_samples=[], deliverable_status=None,
                scientific_compute_seconds=None)


def finish_usage(record,relay,folder):
    if relay:
        ledger=relay.ledger
        with ledger.lock:
            dump(folder/"api_usage.json", ledger.entries)
            record["api_calls"]=len(ledger.entries)+ledger.pending
            record["inflight_api_calls_at_close"]=ledger.pending
            # Upper-bound price estimate; no billing receipt is implied.
            record["cost_usd_upper_bound"]=float(ledger.used)
            record["trial_cap_usd"]=float(ledger.cap)
            record["provider_bound_violation"] = ledger.provider_bound_violation
            ids = sorted({e["provider_model"] for e in ledger.entries if e.get("provider_model")})
            fps = sorted({e["system_fingerprint"] for e in ledger.entries if e.get("system_fingerprint")})
            record.update(reported_model_ids=ids or None, system_fingerprints=fps or None,
                          reported_model_matches_request=ids == [relay.conf["model_id"]] if ids else None,
                          reported_model_matches_declared_version=ids == [relay.conf["model_version"]] if ids else None,
                          observed_model_or_fingerprint_drift=(len(ids)>1 or len(fps)>1) if ids or fps else None)
            usage=[e["usage"] for e in ledger.entries]
            complete = not ledger.pending and all(u and "prompt_tokens" in u and "completion_tokens" in u for u in usage)
            if complete:
                if usage and all(isinstance(u.get("cost"), (float,int)) for u in usage):
                    record["cost_usd"] = sum(u["cost"] for u in usage)
                record["input_tokens"]=sum(u["prompt_tokens"] for u in usage)
                record["output_tokens"]=sum(u["completion_tokens"] for u in usage)
                if all("cached_tokens" in (u.get("prompt_tokens_details") or {}) for u in usage):
                    record["cached_tokens"]=sum(u["prompt_tokens_details"]["cached_tokens"] for u in usage)
            if ledger.denied:
                record["termination"]="cost_limit"
            clock=record.get("timing",{}).get("started_at_unix")
            if clock:
                record["context_samples"]=[dict(elapsed_seconds=e["finished_at_unix"]-clock,
                                                  prompt_tokens=e["usage"]["prompt_tokens"])
                                            for e in ledger.entries if (e["usage"] or {}).get("prompt_tokens") is not None]
    else:
        record.update(api_calls=0, cost_usd=0, input_tokens=0,output_tokens=0,cached_tokens=0)


def run(args):
    paid = args.agent == "terminus-2"
    if args.repeat < 1:
        raise ValueError("Repeat index must be positive")
    conf = {}
    selection = json.loads(Path("experiments/exp01_scaling/selection.json").read_text())
    if args.task not in set(selection["pilot"] + selection["formal"]):
        raise ValueError("Choose a reviewed task from the frozen cohort")
    if paid:
        if not args.authorize_paid or not args.model_config:
            raise ValueError("Select a versioned model config and authorize this metered run")
        conf = json.loads(args.model_config.read_text())
        required = {"model_id","model_version","context_tokens","max_output_tokens","summarize_threshold",
                  "temperature","provider_max_input_tokens","trial_cap_usd","api_key_env","base_url","input_usd_per_million","output_usd_per_million"}
        if set(conf) - required - {"request_timeout_seconds"}:
            raise ValueError("Unknown model configuration fields. Keep secret values in environment variables.")
        endpoint = urlsplit(conf.get("base_url") or "")
        if endpoint.username or endpoint.password or endpoint.query or endpoint.fragment:
            raise ValueError("Do not embed credentials or query parameters in the recorded endpoint")
        for k in required:
            if k not in conf or conf[k] is None or conf[k] == "":
                raise ValueError(f"Missing model configuration: {k}")
    tools_dir=args.tools_dir.resolve() if args.tools_dir else None
    if tools_dir and not list(tools_dir.glob("*.deb")):
        raise ValueError("Agent tools directory contains no .deb packages")
    source = resolve_task(args.checkout.resolve(), args.task)
    uid = uuid.uuid4().hex
    folder = args.output.resolve()/uid
    folder.mkdir(parents=True, mode=0o700)
    if paid and stat.S_IMODE(folder.stat().st_mode) & 0o077:
        folder.rmdir()  # This empty UUID directory was allocated immediately above.
        private = Path(os.environ.get("HORIZONRSI_PRIVATE_RUNS", str(Path.home()/".local/state/horizonrsi/runs")))
        folder = private.resolve()/uid
        folder.mkdir(parents=True, mode=0o700)
        if stat.S_IMODE(folder.stat().st_mode) & 0o077:
            raise RuntimeError("Raw research traces require private storage. Set HORIZONRSI_PRIVATE_RUNS on a POSIX filesystem.")
        print(f"Private trial receipt: {folder/'record.json'}", file=sys.stderr)
    task_dir = folder/"task"
    config = prepare(source,task_dir,args.hours*3600,args.condition,static_network=args.backend in ("offline-docker","bwrap-diagnostic"))
    ctl = dict(benchmark=TBS_COMMIT,task_config=sha(source/"task.toml"),instruction=sha(source/"instruction.md"),
               harness_source={p.name:sha(p) for p in sorted(Path(__file__).parent.glob("*.py"))},
               harbor=HARBOR_VERSION,agent=args.agent,model_config=conf,agent_network="no-network",backend=args.backend,
               tools={p.name:sha(p) for p in sorted(tools_dir.glob("*.deb"))} if tools_dir else {},
               task_hardware=config.get("environment"),verifier=config.get("verifier"))
    dump(folder/"controls.json",ctl)
    digest=hashlib.sha256(json.dumps(ctl,sort_keys=True).encode()).hexdigest()
    record=initial(args.task,source.parent.parent.name,config,args.agent,args.hours*3600,
                   args.condition,args.repeat,uid,conf,digest)
    study={k:ctl[k] for k in ("benchmark","harness_source","harbor","agent","model_config","agent_network","backend","tools")}
    record["backend"] = args.backend
    record["official_oracle_qualified"] = args.task in selection.get("qualified_for_paid", [])
    record["study_digest"]=hashlib.sha256(json.dumps(study,sort_keys=True).encode()).hexdigest()
    dump(folder/"record.json",record)
    try:
        with Relay(conf) if paid else nullcontext() as relay:
            asyncio.run(execute(folder,task_dir,record,conf,relay,backend=args.backend,tools_dir=tools_dir))
            finish_usage(record,relay,folder)
    except Exception as err:
        record["runner_error"]=type(err).__name__
        raise
    finally:
        os.environ.pop("HORIZONRSI_LOCAL_RELAY_TOKEN",None)
        dump(folder/"record.json",record)
        print(folder/"record.json")
    return 0 if record["score"] is not None else 1


def main():
    return run(parse())


if __name__=="__main__":
    raise SystemExit(main())
