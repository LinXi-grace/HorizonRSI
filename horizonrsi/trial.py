"""Thin integration with one Harbor Trial; no training or verifier feedback."""
import asyncio
import hashlib
import importlib.metadata
import json
import os
import shlex
import time
from datetime import datetime
from pathlib import Path

from .adapter import HARBOR_VERSION

# Executed only inside a pinned, isolated task's Docker PID namespace. Preserve
# PID 1 and the current docker-exec ancestry so Harbor can collect artifacts.
QUIESCE = """
import os, signal
keep = {1}
p = os.getpid()
while p > 1 and p not in keep:
    keep.add(p)
    with open('/proc/%d/status' % p) as f:
        p = int(next(s for s in f if s.startswith('PPid:')).split()[1])
for sweep in range(3):
    for name in os.listdir('/proc'):
        if name.isdigit() and int(name) not in keep:
            try:
                os.kill(int(name), signal.SIGSTOP)
            except ProcessLookupError:
                continue
"""


def dump(path, data):
    temp = path.with_suffix(".partial")
    temp.write_text(json.dumps(data, indent=2, ensure_ascii=False, allow_nan=False) + "\n")
    temp.replace(path)


def elapsed(phase):
    if not phase or not phase.get("started_at") or not phase.get("finished_at"):
        return None
    return (datetime.fromisoformat(phase["finished_at"]) - datetime.fromisoformat(phase["started_at"])).total_seconds()


def normalize(raw, record, work, clock):
    ctx = raw.get("agent_result") or {}
    error = raw.get("exception_info") or {}
    kind = error.get("exception_type")
    rewards = (raw.get("verifier_result") or {}).get("rewards")
    score = None
    if rewards:
        score = rewards.get("reward", next(iter(rewards.values())) if len(rewards) == 1 else None)
    valid = raw.get("reward_valid", (error.get("policy") or {}).get("has_valid_reward", True))
    if not raw.get("agent_execution"):
        termination = "infrastructure_error"
    elif kind in ("AgentTimeoutError", "TimeoutError"):
        termination = "timeout"
    elif kind:
        termination = "agent_error" if valid else "infrastructure_error"
    else:
        termination = "normal"
    record.update(actual_seconds=clock.get("active_seconds"), timing=clock,
                  termination=termination, exception_type=kind,
                  rewards=rewards, score=score if valid and clock.get("collection_boundary_ok") else None,
                  harbor_valid_reward=valid if rewards is not None else None,
                  environment_setup_seconds=elapsed(raw.get("environment_setup")),
                  agent_setup_seconds=elapsed(raw.get("agent_setup")),
                  verification_seconds=elapsed(raw.get("verifier")),
                  harbor_agent_phase_seconds=elapsed(raw.get("agent_execution")),
                  input_tokens=ctx.get("n_input_tokens"), output_tokens=ctx.get("n_output_tokens"),
                  cached_tokens=ctx.get("n_cache_tokens"), context_compactions=(ctx.get("metadata") or {}).get("summarization_count"))
    manifest = work / "harbor" / "artifacts" / "manifest.json"
    if manifest.exists():
        entries = json.loads(manifest.read_text())
        submitted = [x for x in entries if x.get("source") in record["declared_artifacts"]]
        record["delivered_artifacts"] = {x["source"]: x["status"] for x in submitted}
        declared = set(record["declared_artifacts"])
        present = {x["source"] for x in submitted if x["status"] == "ok"}
        record["deliverable_status"] = (("complete" if present == declared else "partial" if present else "none") if declared else None)
    # Some agents split the ATIF into continuation files with copied history.
    traces = sorted((work / "harbor" / "agent").glob("trajectory*.json"))
    if traces:
        events = {}
        for path in traces:
            for s in json.loads(path.read_text()).get("steps", []):
                if s.get("source") == "agent" and not s.get("is_copied_context"):
                    fingerprint = (s.get("timestamp"), s.get("step_id"), json.dumps(s.get("tool_calls"),sort_keys=True))
                    events[fingerprint] = s
        record["tool_calls"] = sum(len(s.get("tool_calls") or []) for s in events.values())
    return record


async def with_deadline(run, budget, clock, instruction, environment, context, quiesce):
    start = time.monotonic()
    utc = time.time()
    end = utc + budget
    clock.update(started_at_unix=utc, deadline_unix=end)
    deadline_line = f"Your research deadline is Unix timestamp {end:.3f} UTC."
    armed = asyncio.create_task(asyncio.sleep(budget))
    work = asyncio.create_task(run(instruction=instruction+"\n\n"+deadline_line,
                                   environment=environment, context=context))
    try:
        done, _ = await asyncio.wait((work, armed), return_when=asyncio.FIRST_COMPLETED)
        if work not in done:
            raise TimeoutError("Agent wall-clock deadline")
        return await work
    finally:
        clock["active_seconds"] = time.monotonic() - start
        armed.cancel()
        work.cancel()
        # Quiesce before awaiting agent shutdown/ATIF flush to avoid background
        # jobs continuing to modify outputs while Harbor tears down a session.
        try:
            await quiesce()
            clock["collection_boundary_ok"] = True
        finally:
            clock["boundary_finished_at_unix"] = time.time()
            clock["boundary_after_deadline_seconds"] = max(0.0, clock["boundary_finished_at_unix"] - end)
            await asyncio.gather(work, armed, return_exceptions=True)


async def execute(folder, task_dir, record, conf, relay, *, smoke_agent_path=None,backend="harbor",tools_dir=None,boundary_probe_seconds=0,
                  stage_inputs=None, collect_frozen=None, skip_verification=False):
    os.environ.setdefault("LITELLM_LOCAL_MODEL_COST_MAP", "True")
    from harbor.models.trial.config import TrialConfig
    from harbor.trial.trial import Trial

    if importlib.metadata.version("harbor") != HARBOR_VERSION:
        raise ValueError(f"Expected Harbor wheel {HARBOR_VERSION}")
    agent = {"name":record["agent"], "override_timeout_sec":record["budget_seconds"]}
    if smoke_agent_path:
        if record["run_kind"] != "smoke":
            raise ValueError("Mock injection is limited to synthetic smoke runs")
        agent.pop("name")
        agent["import_path"] = smoke_agent_path
    if relay:
        os.environ["HORIZONRSI_LOCAL_RELAY_TOKEN"] = relay.token
        agent.update(model_name="openai/"+conf["model_id"], base_url=relay.url,
                     model_api_key_name="HORIZONRSI_LOCAL_RELAY_TOKEN",
                     model_api_format="openai_chat_completions",
                     kwargs={"enable_summarize":True, "temperature":conf["temperature"],
                             "proactive_summarization_threshold":conf["summarize_threshold"],
                             "model_info":{"max_input_tokens":conf["context_tokens"],
                                           "max_output_tokens":conf["max_output_tokens"]}})
    ctrl = {"task":{"path":str(task_dir)}, "trial_name":"harbor", "trials_dir":str(folder),
            "agent":agent, "environment":{"type":"docker","delete":True,
              "cpu_enforcement_policy":"limit","memory_enforcement_policy":"limit"}}
    # Harbor derives Docker session IDs from trial names, so simultaneous trials
    # must have distinct names independently of their unique host directories.
    ctrl["trial_name"] = "hz-"+record["run_id"]
    if backend=="bwrap-diagnostic":
        ctrl["environment"]={"import_path":"horizonrsi.bwrap_environment:BwrapEnvironment"}
        record["backend_qualification"]="diagnostic; affinity and per-process address limits; no Docker/cgroup equivalence"
    if backend == "offline-docker":
        ctrl["environment"].pop("type")
        ctrl["environment"]["import_path"] = "horizonrsi.offline_docker:OfflineDockerEnvironment"
    if skip_verification:
        ctrl["verifier"] = {"disable": True}
    trial = await Trial.create(TrialConfig.model_validate(ctrl))
    if tools_dir or stage_inputs:
        setup = trial.agent.setup
        async def setup_with_local_tools(environment):
            # A small, externally staged Debian tool bundle for offline images.
            for i, package in enumerate(sorted(Path(tools_dir).glob("*.deb")) if tools_dir else []):
                destination = f"/tmp/horizonrsi-agent-tool-{i}.deb"
                await environment.upload_file(package, destination)
                answer = await environment.exec(f"dpkg-deb -x {destination} /", user="root")
                if answer.return_code:
                    raise RuntimeError("Agent tool bundle could not be installed in this image")
            answer = await environment.exec("tmux -V && asciinema --version", user="root")
            if answer.return_code:
                raise RuntimeError("Offline agent tools do not run on this image")
            if stage_inputs:
                await stage_inputs(environment)
            return await setup(environment)
        trial.agent.setup = setup_with_local_tools
    original = trial.agent.run
    clock = {}
    async def timed(instruction, environment, context):
        from harbor.environments.docker.docker import DockerEnvironment
        from .bwrap_environment import BwrapEnvironment
        if not isinstance(environment,(DockerEnvironment,BwrapEnvironment)):
            raise ValueError("Timing boundary requires a supported isolated environment")
        async def stop_work():
            if record["run_kind"] in ("oracle","nop"):
                return
            reply = await environment.exec("python3 -I -c " + shlex.quote(QUIESCE), user="root", timeout_sec=12)
            if reply.return_code != 0:
                raise RuntimeError("Could not quiesce researcher processes before grading")
        return await with_deadline(original,record["budget_seconds"],clock,instruction,environment,context,stop_work)
    from harbor.trial.hooks import TrialEvent

    async def collect_workspace(_event):
        environment = trial.agent_environment
        if collect_frozen and clock.get("collection_boundary_ok"):
            await collect_frozen(environment)
        if smoke_agent_path and boundary_probe_seconds:
            # Delay collection past the scripted detached writer in the regression fixture.
            await asyncio.sleep(boundary_probe_seconds)
        if clock.get("collection_boundary_ok") and record["run_kind"] in ("experiment","smoke"):
            record["workspace_snapshot"] = "unavailable"
            try:
                async with asyncio.timeout(90):
                    await environment.upload_file(Path(__file__).with_name("workspace.py"),"/tmp/horizon-collect.py")
                    result = await environment.exec(f"python3 /tmp/horizon-collect.py {clock['started_at_unix']} /tmp/horizon-work.tgz",
                                                    user="root",timeout_sec=60)
                    if result.return_code == 0:
                        await environment.download_file("/tmp/horizon-work.tgz", folder/"workspace.tgz")
                        await environment.download_file("/tmp/horizon-work.tgz.json", folder/"workspace.json")
                        record["workspace_snapshot"] = "workspace.json"
            except Exception as err:
                record["workspace_snapshot_error"] = type(err).__name__
    trial.add_hook(TrialEvent.AGENT_END,collect_workspace)
    trial.agent.run = timed
    # Short alias for artifacts/logs; its target contains Harbor's full, run-unique name.
    (folder/"harbor").symlink_to(ctrl["trial_name"], target_is_directory=True)
    result = await trial.run()
    return normalize(result.model_dump(mode="json"), record, folder, clock)
