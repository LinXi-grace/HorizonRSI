# Execution environment and upstream semantics

**Primary execution host** — `reference-linux`. The machine-specific macOS measurements below are historical development evidence. See [reference server deployment and tests](reference-server.md) for server qualification.

## Prior macOS setup

The local trial coordinator uses Python 3.12.3 and Harbor 0.27.0. The TBS authoring snapshot is commit `50cbed2961c727f85e5af38b0e4fb6b00a28eff0` from 28 November 2026. It contains 96 public tasks across five domains. All 96 specify 28,800 seconds for the agent and a separate verifier. All 96 task environments request public networking. The official GitHub release v0.1.0 at `f81afac4f11048e77a15dfc8fb1dbfb897fea0ce` contains 70 tasks. The Hub dataset allowlist on the chosen commit still contains 70 entries. Every release task's full directory tree has changed since the tag, including possible metadata and documentation changes. Compare HorizonRSI scores within the pinned snapshot. [Task versions](../results/upstream_task_versions.csv) · [Authoring snapshot](https://github.com/harbor-framework/terminal-bench-science/tree/50cbed2961c727f85e5af38b0e4fb6b00a28eff0) · [v0.1.0 release](https://github.com/harbor-framework/terminal-bench-science/releases/tag/v0.1.0)

| Component | Local measurement |
|---|---|
| Host | macOS 15.3.1, Apple M2, 8 logical CPUs, 16 GiB unified RAM, 8 Apple GPU cores |
| Container runtime | Docker Desktop 29.1.3, Linux AArch64 guest, 8 CPUs, 8,217,731,072 bytes RAM (7.65 GiB), no CUDA device |
| Storage | 7.5 GiB free on the 460 GiB data volume before acquisition. The TBS shallow checkout and object store occupy approximately 2.6 GiB. Docker images use the same host volume. |
| Existing lab server | x86-64 Linux 5.15, 48 CPUs, 566 GiB RAM, RTX 3090 24 GiB. The research volume had 122 GiB free. Python 3.8 and bubblewrap are installed. Docker, Podman, Apptainer and a Docker daemon socket were absent. No system-level software was installed there. |
| Sources | Harbor Git tag v0.27.0 points to `96c86af3bc6d7e92f21fc771d21273be4714c8e9`. PyPI wheel SHA-256 is `79c4eea06e02229e36d85a584b447c907f936b52c02368ded9d0a1bb27bd3a00`. Both upstream projects use Apache-2.0. |

Run `bash scripts/bootstrap.sh` from a fresh checkout to install Harbor and obtain the two pinned upstream projects. Set `PYTHON_BIN` to an appropriate Python 3.12+ executable if needed. The upstream working trees and virtual environment are local, ignored directories. A clean import, CLI help/version check and dependency-integrity check passed on the Mac. The actual transitive package set is recorded in the [local dependency snapshot](harbor-macos-arm64-py312.txt). Additional task data or base images may require downloads at build time. The upstream licenses govern their code. Task authors document dataset licenses and provenance per task. [Install Harbor](https://docs.harborframework.com/getting-started/installation) · [TBS contributor guide](https://github.com/harbor-framework/terminal-bench-science/blob/50cbed2961c727f85e5af38b0e4fb6b00a28eff0/CONTRIBUTING.md)

## Timing, termination and scoring

| Quantity | Meaning in Harbor v0.27.0 |
|---|---|
| Environment setup | The trial's `environment_setup` wraps environment start. Initial image pull/build, container creation and readiness can contribute. Exact image-build time needs a separately timed build or backend logs. Preserve whether a cached image was used. |
| Agent setup | `agent_setup` covers agent setup/installation, with a distinct timeout. It precedes agent execution. |
| Agent execution | The effective timeout is the minimum of the override (otherwise the task value) and any configured cap, times the multiplier. `asyncio.wait_for(agent.run(...))` covers model/API waits and in-episode tools. The result's `agent_execution` timer surrounds phase setup as well as the timed coroutine, so a small overrun in the recorded duration is possible. There is no generic local 8-hour ceiling. Twenty-four hours is a supported configuration, not an empirically completed endurance run. Machine sleep, network disruption, an agent's own turn limit, and model/provider limits can all end a trial earlier. |
| Verifier | On single-step tasks Harbor synchronizes agent logs, collects declared artifacts, stops the separate-mode agent environment and invokes the native verifier. The verifier phase includes separate environment startup and artifact transfer. The verifier execution timeout applies to the actual verifier coroutine. A reward with `reward_valid=false` must be distinguished from one counted as a scientific result. |
| End states | A clean early return is graded. Agent timeout and nonzero agent exit normally trigger grading on saved outputs and allow a valid reward. Certain API failures trigger grading but the result is flagged invalid. Environment setup and authentication failures suppress grading. Verifier failures can leave rewards missing. Preserve error type, validity flag and raw reward. |

Harbor cancels the agent coroutine at timeout. Detached shell children are a separate issue: native collection can happen before the environment is stopped. A strict boundary for background-computed artifacts requires testing at the container/filesystem level. Reserve interrupted or externally suspended jobs for an explicit failure category. [Single-step path](https://github.com/harbor-framework/harbor/blob/96c86af3bc6d7e92f21fc771d21273be4714c8e9/src/harbor/trial/single_step.py) · [Trial implementation](https://github.com/harbor-framework/harbor/blob/96c86af3bc6d7e92f21fc771d21273be4714c8e9/src/harbor/trial/trial.py) · [Error classification](https://docs.harborframework.com/jobs/error-classification)

## Agent, telemetry and isolation

Harbor implements Oracle, NOP, Terminus-2, and adapters to installed agents such as Codex, Claude Code, OpenCode and mini-SWE-agent. Native Terminus-2 supports LiteLLM and a configurable API base. Its default loop has 1,000,000 episodes as a practical ceiling. Native summarization defaults on, with proactive compaction at 8,000 free tokens. Fix model context metadata and agent kwargs across experimental cells. A different provider or agent can expose different telemetry. [Agent interface](https://docs.harborframework.com/agents/pre-integrated-agents) · [Pinned Terminus implementation](https://github.com/harbor-framework/harbor/blob/96c86af3bc6d7e92f21fc771d21273be4714c8e9/src/harbor/agents/terminus_2/terminus_2.py)

Raw trial results carry separate phase timestamps, model/agent identity, exceptions, verifier rewards and optional input/output/cached-token and USD totals. Harbor's input token count includes cached tokens. ATIF trajectories can record tools and per-step metrics. Terminus-2 records compaction and can emit terminal recordings. HTTP retry count, exact invoice cost, maximum resident memory and scientific CPU time require separate measurements when unavailable in these files. Provider identifiers and pricing matter for cost inference. [ATIF](https://docs.harborframework.com/agents/atif) · [Trial result schema](https://github.com/harbor-framework/harbor/blob/96c86af3bc6d7e92f21fc771d21273be4714c8e9/src/harbor/models/trial/result.py)

Within a run, ordinary files survive context compaction. After teardown, declared artifacts, logs and collected trajectory survive. A full filesystem snapshot requires an explicit capture. The agent should only see its task environment and instruction. Mounting the upstream repository into the agent container exposes public solutions. Upstream authoring policy gives the agent internet access, including routes to public copies of solutions. Reproducible local trials must state the actual egress policy for both arms; offline or allowlisted studies constitute a protocol variant. The separate test container normally accepts only declared outputs and uses its own native tests. [Task template](https://github.com/harbor-framework/terminal-bench-science/blob/50cbed2961c727f85e5af38b0e4fb6b00a28eff0/task-template.toml) · [Artifacts](https://docs.harborframework.com/tasks/artifacts) · [Separate verifier](https://docs.harborframework.com/tasks/separate-verifier)

## Docker Desktop isolation verification

The LinuxKit 6.12.54 VM here reports `# CONFIG_NFT_FIB_INET is not set`. Harbor 0.27.0 uses this flag for its dynamic egress control. With the stock Docker backend the original IOD Oracle ran twice in about seven seconds, but its separate verifier could not start. The local adapter supplies Harbor's own single-service Compose overlay (`network_mode: none`) when an environment requests a fixed offline policy. Before any grading or agent call it checks the engine's recorded `HostConfig.NetworkMode` and attached networks. Both must identify the isolated `none` network. The adapter rejects changes of network mode within a container, allowlists and offline task-defined multi-service Compose. Public agent plus offline verifier is possible because each runs in its own container. For a fully offline agent trial the agent environment must also request no-network. Image building uses the network separately from task execution. [Backend implementation](../horizonrsi/offline_docker.py) · [Harbor network-policy source](https://github.com/harbor-framework/harbor/blob/96c86af3bc6d7e92f21fc771d21273be4714c8e9/src/harbor/environments/docker/docker.py)

In a local test of the unmodified IOD task the original agent-phase configuration allowed network access and the verifier had none. Two official Oracle trials scored 1 and an empty NOP scored 0. The Oracle phases took 7.18 and 7.64 seconds. The corresponding verifier phases took 4.16 and 4.25 seconds. Build-only cold time and peak memory were not instrumented. The local builder used a digest-verified official Python image and an isolated anonymous Docker client configuration because Docker Desktop's credential helper stalled while accessing Docker Hub. [Phase timings and failures](../results/iod_native_receipts.json)

A system with a working public Docker pull can reproduce the controlled run from the project root:

```sh
PYTHONPATH=. HARBOR_TELEMETRY=0 .venv/bin/harbor run \
  -p .upstream/terminal-bench-science/tasks/earth-sciences/atmospheric-sciences/iod-mode-separation \
  -e horizonrsi.offline_docker:OfflineDockerEnvironment -a oracle -k 2 -n 1 \
  --job-name iod-oracle-check --jobs-dir runs/oracles
```

For the Desktop-specific anonymous-build fallback, resolve the socket **before** changing the client configuration. Use a fresh temporary directory, keeping the user's normal registry configuration intact. This is only needed when the regular Docker build stalls on the public registry's credential lookup. The tested fallback used `python:3.12-slim-bookworm` with ARM64 manifest `sha256:209c477b2d5268b578d813ae5a4668682b55252a5b32ad1148dd49e937119101`. A host proxy was used to download and validate the pinned manifest and every blob directly from Docker's Distribution API. The mirror search did not change task Dockerfiles.

```sh
export DOCKER_HOST="$(docker context inspect desktop-linux --format '{{(index .Endpoints "docker").Host}}')"
export DOCKER_CONFIG="$(mktemp -d)"
echo '{"auths":{"https://index.docker.io/v1/":{}},"cliPluginsExtraDirs":["/Applications/Docker.app/Contents/Resources/cli-plugins"]}' > "$DOCKER_CONFIG/config.json"
export DOCKER_BUILDKIT=0 COMPOSE_BAKE=false
```

A fresh runner should record newly resolved base-image digests before comparisons, especially for tasks with floating upstream tags. On the measured Docker backend CPU and memory limits are enforced, while the task's configured storage size is metadata and depends on free local disk and the Docker Desktop disk limit. Host storage measured approximately 3 GiB free after the initial IOD validations. Existing unrelated images and containers were preserved.
