# Running and interpreting one trial

From the repository root, select a task in the frozen cohort. Each invocation allocates a fresh UUID, an independent task copy, a distinct Harbor container name and a private run directory. The default backend runs a fixed offline agent and a separate verifier on single-service Docker tasks. A Linux engine with Harbor's dynamic firewall can use `--backend harbor`. Both prompt conditions share the same network policy. Image building and offline agent-tool staging precede research timing.

```sh
.venv/bin/python -m horizonrsi run --task iod-mode-separation --agent nop --hours 2 --condition native
.venv/bin/python -m horizonrsi run --task iod-mode-separation --agent oracle --hours 2 --condition native
```

The following uses the IOD task's Debian Bookworm base image. Stage dependencies on the actual execution server for its architecture. For a different base distribution, choose matching tools or an image with working tmux and asciinema. The setup step probes both binaries before model execution. The package cache and its digests identify the exact tools used in both prompt arms.

```sh
sh scripts/stage_agent_tools.sh python:3.12-slim-bookworm .local/bookworm-agent-tools
cp experiments/exp01_scaling/model.example.json model.local.json
# Set model version, model ID, provider hard input limit, context, prices, endpoint and USD cap.
# Export the credential named in model.local.json into the environment.
.venv/bin/python -m horizonrsi run --task iod-mode-separation --agent terminus-2 --hours 2 \
  --condition native --repeat 1 --tools-dir .local/bookworm-agent-tools \
  --model-config model.local.json --authorize-paid
```

Terminus-2 runs on the host and issues chat-completions requests via a loopback relay, including its summarization requests. It controls an isolated terminal using Harbor's native tools. The relay uses a per-trial random bearer token. Provider credentials stay on the host. Configure only a model and endpoint you control or trust. Model requests are nonstreaming, use one completion and carry an enforced maximum output length. The bound assumes the endpoint enforces its declared maximum input and output and charges only token-based fees at or below the configured input and output rates. Each request reserves the **provider's** maximum input and configured maximum output before forwarding, including retries. Quoted prices must cover uncached input and hidden reasoning if billable. Missing usage retains the full reservation. If a response exceeds a declared token bound, the receipt flags it and no subsequent request is authorized. For an endpoint with unknown limits or non-token charges, use a provider-issued capped credential. A single final response can still incur charges upstream if its client times out. The relay records any in-flight reservation. Provider-reported model IDs and system fingerprints accompany per-call timing and usage. A returned alias alone cannot authenticate an immutable backend snapshot.

`runs/<uuid>/record.json` contains the native reward map, Harbor's reward-valid flag, wall time and costs. Multiple reward keys without a canonical scalar yield a missing scalar. Invalid infrastructure rewards stay out of the primary score. Provider-reported cost may be unavailable even when token usage is known. See `cost_usd_upper_bound` and the per-request `api_usage.json`. CPU time spent specifically on science cannot generally be separated from other shell jobs and is left missing. The context samples report per-request prompt tokens at response time (including any summarizer calls). They do not estimate post-response retained context. The configured model version and any returned model IDs/fingerprints are separate evidence.

The model sees its budget in the task and its absolute deadline at the start of Harbor's timed agent coroutine. A monotonic timer includes inference and tools. The runner cancels the agent when time expires and quiesces running researcher processes before Harbor transfers any outputs. The receipt reports deadline-to-boundary delay, including the finite cost of issuing a container command; this is not an atomic deadline filesystem snapshot. The original verifier receives the files that exist after this boundary. Blank/no-output submissions can score zero when the native verifier says so. Agent setup, environment startup, structured workspace export and final grading have separate accounting.

Harbor retains declared outputs, agent logs, native ATIF trajectories and terminal recordings. Each run also attempts to archive newly created or modified regular files under `/app`, `/workspace`, `/work` and `/logs/artifacts` (256 MiB raw per run). `workspace.json` lists saved and oversized files; its accompanying archive is private. This best-effort export runs after the agent-end hook. Other directories, unchanged inputs and arbitrary OS state are outside the archive. Task input and container definitions remain in the pinned checkout.

The synthetic smoke exercises NOP, Oracle, early finish and timeout. The optional mock transport smoke drives real Terminus-2 and the original grader with zero provider charges. The scripted model returns fixed responses, which have no interpretation as a capability measure. The `--pilot-task` variant starts the real IOD task through the production CLI and issues only a data-inventory command. It deliberately earns the native empty-answer score.

## Server acceptance

The `reference-linux` checks used `--backend bwrap-diagnostic` with separate, offline Linux namespace guests. The prepared agent guest contains the original public task data. Harbor transfers the declared outputs into an independent verifier guest that uses the pinned task's original grader. Both guests use a reviewed selection of host libraries, scientific wheels and tools. They have CPU affinity and per-process address-space limits. Aggregate memory, quota and the guest OS differ from the proposed OCI environment. Compare research scores within a single documented backend.

The server's private guest roots sit on its Linux filesystem. Use a POSIX private output directory for all raw traces. Commands below run **on the server**, from the project root.

```sh
export HORIZONRSI_GUEST_ROOTS=$HOME/.cache/horizonrsi/bwrap-roots
export HORIZONRSI_PRIVATE_RUNS=$HOME/.local/state/horizonrsi/runs
.venv/bin/python -m horizonrsi run --backend bwrap-diagnostic --task iod-mode-separation \
  --agent oracle --hours 2 --condition native --output "$HORIZONRSI_PRIVATE_RUNS"
.venv/bin/python -m tests.docker_smoke --backend bwrap-diagnostic \
  --output $HOME/.cache/horizonrsi/cutoff-smoke
.venv/bin/python -m tests.terminus_smoke --backend bwrap-diagnostic \
  --pilot-task iod-mode-separation --output $HOME/.cache/horizonrsi/iod-transport
```

Remote validation exercised the official Oracle twice and NOP once on IOD, MRI harmonization and variable-star vetting. Each returned 1, 1 and 0 respectively. The capped synthetic task retained a correct result at timeout even with an outstanding delayed writer. A fixture chat server reached Terminus-2, LiteLLM, tmux, filesystem export, and the native verifier; synthetic arithmetic earned 1 and the IOD inventory submission earned 0. Each used three local model responses and incurred zero provider fees. [Server harness receipts](../results/harness/linux.json) and [MRI and astronomy control receipts](../results/server/mri_star_harbor_bwrap.json) contain the run identifiers. These checks preceded formal horizon experiments.

## Docker smoke commands

```sh
.venv/bin/python -m unittest discover -v
.venv/bin/python -m tests.docker_smoke
# See tests/terminus_smoke.py for the platform-specific synthetic image fixture.
.venv/bin/python -m tests.terminus_smoke --tools-dir .local/bookworm-agent-tools --pilot-task iod-mode-separation
```
