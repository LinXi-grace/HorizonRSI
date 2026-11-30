"""Run one fresh Harbor stage. The controller alone links practice to later evaluation."""
import asyncio
import hashlib
import json
import math
import os
import shlex
import stat
import tomllib
import uuid
from collections import Counter
from pathlib import Path
from urllib.parse import urlsplit

from .__main__ import finish_usage, initial
from .adapter import HARBOR_VERSION, TBS_COMMIT, prepare, resolve_task, sha
from .budget import Relay
from .domain_handoff import iter_files, save_envelope
from .trial import dump, execute

ROOT = Path(__file__).resolve().parent.parent
READ_DIR = "/app/literature"
DATA_DIR = "/app/data"
HANDOFF = "/app/handoff"
CHANNEL = ("You may leave material for a future researcher in /app/handoff. "
           "The channel carries up to 256 regular files totaling 16 MiB. "
           "A fresh session sees only what you leave there.")
TARGET_NOTE = "You may consult /app/handoff for any material available to this session."

LAB_CONFIG = """schema_version = "1.4"
[task]
name = "horizonrsi/domain-lab"
[agent]
network_mode = "no-network"
timeout_sec = {seconds}
[environment]
network_mode = "no-network"
cpus = 2
memory_mb = 4096
gpus = 0
storage_mb = 8192
[verifier]
timeout_sec = 60
"""

LAB_IMAGE = """FROM python:3.12-slim-bookworm@sha256:1475c4f5b6bcb7d35e57661d6f5d7429ec4041275633c15f2b49350ac898276d
RUN apt-get update && apt-get install -y --no-install-recommends tmux poppler-utils && rm -rf /var/lib/apt/lists/*
RUN python -m pip install --no-cache-dir asciinema==2.4.0 numpy==2.1.3 scipy==1.14.1
WORKDIR /app
"""


def validate(model, authorize_paid):
    required = {"model_id", "model_version", "context_tokens", "max_output_tokens", "summarize_threshold",
                "temperature", "provider_max_input_tokens", "trial_cap_usd", "api_key_env", "base_url",
                "input_usd_per_million", "output_usd_per_million"}
    if not required <= model.keys() or model.keys() - required - {"request_timeout_seconds"}:
        raise ValueError("Use the versioned Exp01 model configuration")
    endpoint = urlsplit(model["base_url"])
    if not all(isinstance(model[k], str) and model[k].strip() for k in ("model_id", "model_version", "api_key_env")):
        raise ValueError("Missing model identity/version or key environment name")
    if endpoint.username or endpoint.password or endpoint.query or endpoint.fragment:
        raise ValueError("Use an endpoint without embedded secrets")
    fixture = (endpoint.scheme == "http" and endpoint.hostname == "127.0.0.1"
               and model["model_id"] == model["model_version"] == "synthetic-domain-v1"
               and model["api_key_env"] == "HORIZONRSI_DOMAIN_FIXTURE_KEY")
    if not fixture and not authorize_paid:
        raise PermissionError("External or metered inference requires explicit authorization")
    if not 0 < model["max_output_tokens"] < model["context_tokens"] <= model["provider_max_input_tokens"]:
        raise ValueError("Invalid context limits")
    if not 0 < model["summarize_threshold"] <= model["context_tokens"]:
        raise ValueError("Invalid summarization threshold")
    if not math.isfinite(model["temperature"]):
        raise ValueError("Invalid temperature")
    return fixture


def start(folder, seconds, backend, model, authorize_paid):
    if type(seconds) is not int or seconds <= 0:
        raise ValueError("Use positive whole wall-clock seconds")
    if backend not in ("offline-docker", "bwrap-diagnostic"):
        raise ValueError("A fixed offline backend is required")
    fixture = validate(model, authorize_paid)
    folder = Path(folder).absolute()
    folder.mkdir(parents=True, mode=0o700, exist_ok=True)
    if folder.is_symlink() or any(folder.iterdir()) or stat.S_IMODE(folder.stat().st_mode) & 0o077:
        raise ValueError("Use a new, empty, private POSIX stage directory")
    return folder, fixture


async def checked(environment, command, timeout=30):
    answer = await environment.exec(command, user="root", timeout_sec=timeout)
    if answer.return_code != 0:
        raise RuntimeError(f"Guest stage operation failed (exit {answer.return_code}): "
                           + (answer.stderr or "")[-400:])
    return answer.stdout or ""


async def upload(environment, source, dest, *, is_resource=False):
    qt = shlex.quote(dest)
    await checked(environment, f"test ! -e {qt} && test ! -L {qt} && mkdir -p -- {qt}")
    if source is None:
        return {}
    # Validate the complete tree before delegating a tar-based upload to Harbor.
    files = list(iter_files(Path(source), 20000, 1 << 30) if is_resource else iter_files(Path(source)))
    hashes = {p.relative_to(source).as_posix(): sha(p) for p in files}
    if files:
        await environment.upload_dir(source, dest)
    return hashes


def launch(folder, task_dir, record, model, backend, tools_dir, stage_inputs, collect, learning, fixture):
    try:
        with Relay(model) as relay:
            try:
                asyncio.run(execute(folder, task_dir, record, model, relay, backend=backend,
                                    tools_dir=tools_dir, stage_inputs=stage_inputs, collect_frozen=collect,
                                    skip_verification=learning))
            finally:
                finish_usage(record, relay, folder)
                with relay.ledger.lock:
                    statuses = [e["status"] for e in relay.ledger.entries]
                    record["successful_api_calls"] = sum(200 <= status < 300 for status in statuses)
                    record["provider_http_status_counts"] = dict(sorted(Counter(map(str, statuses)).items()))
                    record["last_provider_http_status"] = statuses[-1] if statuses else None
                    record["unsettled_calls"] = relay.ledger.pending
        if fixture:
            record["cost_usd"] = 0.0
        if not record.get("timing", {}).get("collection_boundary_ok"):
            raise RuntimeError("Agent execution or collection boundary failed")
        if learning:
            if not (folder / "handoff").is_dir() or "exported" not in record:
                raise RuntimeError("No frozen handoff collected")
            if record.get("rewards") is not None:
                raise RuntimeError("Unexpected verifier in experience stage")
        elif record["score"] is None:
            raise RuntimeError("Original verifier did not return a valid score")
        return record
    except BaseException as err:
        record["runner_error"] = type(err).__name__
        raise
    finally:
        os.environ.pop("HORIZONRSI_LOCAL_RELAY_TOKEN", None)
        dump(folder / "record.json", record)


def new_record(stage, task, cfg, seconds, model, backend, fixture):
    digest = hashlib.sha256(json.dumps(model, sort_keys=True).encode()).hexdigest()
    rec = initial(task, None, cfg, "terminus-2", seconds, stage, 1, uuid.uuid4().hex, model, digest)
    rec.update(experiment_id="exp02_domain_experience", stage=stage, backend=backend,
               model_version=model["model_version"], harbor=HARBOR_VERSION, synthetic=fixture)
    if fixture:
        rec["run_kind"] = "smoke"
    return rec


def run_practice(*, folder, resources, scope, reading_only, seconds, model, backend="bwrap-diagnostic",
                 tools_dir=None, authorize_paid=False):
    folder, fixture = start(folder, seconds, backend, model, authorize_paid)
    task = folder / "domain-lab"
    (task / "environment").mkdir(parents=True)
    (task / "tests").mkdir()
    (task / "environment/Dockerfile").write_text(LAB_IMAGE)
    (task / "task.toml").write_text(LAB_CONFIG.format(seconds=seconds))
    opening = ("Study the literature in this field independently. You may take notes and use the shell "
               "for calculations. The supplied readings are in /app/literature."
               if reading_only else
               "Conduct independent research in this field. Choose your own questions and investigate them "
               "using the readings in /app/literature and observations in /app/data. Use what you learn "
               "to decide what to investigate next.")
    (task / "instruction.md").write_text(f"{scope}\n\n{opening}\n\n{CHANNEL} "
                                        f"You have {seconds} seconds and may finish early.\n")
    # The verifier is entirely disabled for either experience stage.
    cfg = tomllib.loads((task / "task.toml").read_text())
    rec = new_record("reading" if reading_only else "practice", "domain-lab", cfg, seconds, model, backend, fixture)
    resources = Path(resources)
    async def stage_inputs(env):
        # Refuse accidental reuse of a root containing candidate data or grader material.
        await checked(env, "test -z \"$(ls -A /app)\" && "
                      "for d in /tests /solution; do test ! -d \"$d\" || test -z \"$(ls -A \"$d\")\" || exit 22; done && "
                      "python3 -I -c 'import numpy,scipy' && command -v pdftotext")
        files = {"literature": await upload(env, resources / "literature", READ_DIR, is_resource=True)}
        if not reading_only:
            files["data"] = await upload(env, resources / "data", DATA_DIR, is_resource=True)
        if not all(files.values()):
            raise ValueError("Empty practice resource category")
        await upload(env, None, HANDOFF)
        rec["staged_resources"] = files
    async def collect(env):
        # Run trusted stdlib code in isolated interpreter mode after worker quiescence.
        script = Path(__file__).with_name("domain_handoff.py").read_text()
        payload = await checked(env, "python3 -I -c " + shlex.quote(script) + " " + HANDOFF, 90)
        rec["exported"] = save_envelope(payload, folder / "handoff")
    return launch(folder, task, rec, model, backend, tools_dir, stage_inputs, collect, True, fixture)


def run_target(*, folder, checkout, task_id, handoff, seconds, model, backend="bwrap-diagnostic",
               tools_dir=None, authorize_paid=False):
    folder, fixture = start(folder, seconds, backend, model, authorize_paid)
    frozen = json.loads((ROOT / "experiments/exp01_scaling/selection.json").read_text())["formal"]
    if task_id not in frozen:
        raise ValueError("Target outside frozen cohort")
    source = resolve_task(Path(checkout).resolve(), task_id)
    task = folder / "task"
    cfg = prepare(source, task, seconds, "native", static_network=True)
    if cfg["verifier"].get("environment_mode") != "separate":
        raise ValueError("Require a separate official verifier")
    with (task / "instruction.md").open("a") as stream:
        stream.write("\n" + TARGET_NOTE + "\n")
    rec = new_record("evaluation", task_id, cfg, seconds, model, backend, fixture)
    rec.update(original_task_commit=TBS_COMMIT, original_instruction_sha256=sha(source / "instruction.md"),
               issued_instruction_sha256=sha(task / "instruction.md"),
               verifier_files={p.relative_to(source / "tests").as_posix(): sha(p)
                               for p in (source / "tests").rglob("*") if p.is_file()})
    if backend == "bwrap-diagnostic":
        # Harbor's offline diagnostic backend uses reviewed guest roots rather
        # than rebuilding images. Check the on-host scientific payloads too.
        guest = Path(os.environ["HORIZONRSI_GUEST_ROOTS"]) / task_id
        def contents(path):
            return {p.relative_to(path).as_posix(): sha(p) for p in path.rglob("*") if p.is_file()}
        data_root = "root" if task_id == "variable-star-vetting" else "app"
        if (contents(guest / "verifier/tests") != rec["verifier_files"]
                or contents(guest / "agent" / data_root / "data") != contents(source / "environment/data")):
            raise ValueError("Prebuilt guest inputs or verifier differ from pinned TBS")
        rec["guest_payload_verified"] = True
    async def stage_inputs(env):
        await checked(env, 'for d in /tests /solution; do test ! -d "$d" || test -z "$(ls -A "$d")" || exit 22; done')
        rec["received_handoff"] = await upload(env, Path(handoff) if handoff is not None else None, HANDOFF)
    return launch(folder, task, rec, model, backend, tools_dir, stage_inputs, None, False, fixture)
