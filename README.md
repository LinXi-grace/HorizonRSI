# HorizonRSI

**Does prior scientific practice help an agent make better decisions on its next task?** HorizonRSI studies transfer with fixed model weights. An agent investigates a related dataset, saves work, and starts a fresh session on the target. The evaluator scores its final submission independently.

[Full pilot results](results/pilot/README.md) · [研究摘要（中文）](docs/pilot.zh.md) · [Experience-transfer implementation](horizonrsi/domain_runtime.py) · [Experiment protocol](experiments/exp02_domain_experience/README.md)

## Findings from the DeepSeek pilots

| Experiment | Evidence | Finding |
|---|---|---|
| Six Terminal-Bench-Science tasks | 24 submissions across solve budgets and prior exploration | One full pass. At the same 8-hour solve limit, direct and exploration arms both scored 0/6. EEG checks fell from 46/48 to 40/48 with exploration. |
| Sequential ECG classification | Three UCR tasks with fresh cold-start comparisons | With exploration, the agent classified 2 more ECG200 traces, 76 fewer TwoLeadECG traces and 3 more ECGFiveDays traces correctly. |
| Fixed-workspace follow-up | Three fresh TwoLeadECG runs per condition | Mean accuracy was 99.18% with an empty handoff and 94.21% with the same saved workspace. The strongest evidence here concerns this particular handoff. |

**Candidate selection.** In one repeat, the agent saved six sets of predictions. Its submission scored 1,070/1,139. The strongest saved candidate scored 1,078/1,139 in a retrospective audit. This identifies a net difference of eight correct classifications; choosing that candidate prospectively would require a selection rule that works with only training data.

Rebuild every table from the published aggregate receipts with `python3 analysis/pilot_report.py`. The script runs locally without API access or dependencies. The protocols below describe the wider experimental design. The table above reports the conditions actually run.

## Experiment 02

**Can scientific agents acquire expertise through independent research in a narrow domain and use it on a later task with fixed model weights?** Experiment 02 provides real observations and an offline reading library, freezes the files the researcher chooses to carry, and evaluates them in a fresh Harbor session on an independent Terminal-Bench-Science target. It compares practice with time-matched reading, a cold start and an equal-total-time direct solution. The first two pilot fields are variable-star photometry and tropical ocean variability. [Experiment 02 protocol, resources and commands](experiments/exp02_domain_experience/README.md) · [English runtime guide](experiments/exp02_domain_experience/runtime.md)

## Experiment 01

**Can a scientific agent turn a larger, known time allowance into a better final result when it cannot ask the grader for feedback?** Experiment 01 crosses five independent wall-clock budgets (2, 4, 8, 16 and 24 hours) with two instructions. A single agent can finish early in both arms. HorizonRSI adds brief guidance to use experimental evidence, keep useful notes and revise research decisions. It measures within-task adaptation. The project name refers to a longer-term research agenda.

The project uses Terminal-Bench-Science (TBS) tasks, Harbor's task lifecycle and the upstream verifier. The authoring snapshot has 96 public task directories and a 70-entry release manifest. The six selected tasks form a fixed subset for this study. Scores are specific to the pinned commit, fixed compute and offline agent environment. [Experiment protocol and cost scenarios](docs/protocol.md) · [Closest prior experiments, in Chinese](docs/related-work.zh.md) · [Environment, upstream versions and timing semantics](docs/environment.md)

## Execution host

The reference deployment uses an x86-64 Linux CPU environment. The six workflows can run on a CPU host. Keep API credentials in the host environment and use a private directory for paid trial outputs. [Reference server deployment](docs/reference-server.md)

## Initial harness validation

All six candidates passed twice from measured inputs in Linux CPU screening; every NOP scored zero. The three pilots subsequently passed the complete Harbor lifecycle on this server with a diagnostic Bubblewrap backend. A real Terminus-2 connection to a local scripted service, timeout collection and analysis rendering also passed. Full Docker-equivalent memory enforcement on this host remains unresolved. These initial harness checks incurred no model API fees. [Screening and all failures](docs/task_screening.md) · [Server harness receipts](results/harness/linux.json) · [Separate OCI check](docs/server_oci.md)

## Install

The coordinator requires Python 3.12+ and Git. The standard container backend requires Docker with Compose. The reference server installation uses the diagnostic backend described in its deployment note. Run the following from the repository root. Initial image builds and dataset downloads have separate storage and network requirements. Bootstrap fetches the pinned dependencies. Its sparse TBS checkout includes the resource specifications for all 96 tasks and complete worktrees for the six selected tasks.

```sh
bash scripts/bootstrap.sh
.venv/bin/python -m horizonrsi --help
.venv/bin/python -m unittest discover -s tests -v
```

The TBS commit is `50cbed2961c727f85e5af38b0e4fb6b00a28eff0`. Harbor is v0.27.0 at `96c86af3bc6d7e92f21fc771d21273be4714c8e9`. The original release, metadata and current task trees can differ. [Task version map](results/upstream_task_versions.csv) · [Harbor](https://github.com/harbor-framework/harbor) · [TBS](https://github.com/harbor-framework/terminal-bench-science)

## Scientific tasks and selection

All public task IDs are represented in the [inventory](results/task_metadata.csv), with machine-readable records in [JSON](results/task_metadata.json). Review focuses on whether a full scientific computation fits well inside two hours, uncertainty about the right method, real inputs, verifier behavior and data availability. A short script that merely copies a precomputed solution gives no standalone estimate of necessary physical compute. The six selected tasks include method and admission notes. Other inventory entries contain task identifiers, classification and resource metadata. Missing time or reward means no measurement.

| Formal candidate | What the workflow tests | Pilot |
|---|---|---|
| mri-harmonization | Harmonize repeated MRI measurements while accounting for scanner effects | Yes |
| eeg-erp-recovery | Estimate event-related signals with timing and participant quality issues | |
| clinical-metadata-recovery | Reconcile inconsistent metadata and recover specimen identities | |
| variable-star-vetting | Infer class and period from time series with aliases | Yes |
| internal-tide-flux | Reconstruct internal-tide energy flux from sparse oceanographic observations | |
| iod-mode-separation | Separate climate variability modes under changing teleconnections | Yes |

The [60-cell preflight](results/grid_preflight.json) checked the rendered prompt, timeout, prompt contrast and byte identity of the original grader files for every formal task and budget.

The [selection file](experiments/exp01_scaling/selection.json) identifies the 3 pilot and 6 formal tasks. The same tasks stay in both prompt conditions. Oracle trials and native NOP controls use no model API. To repeat the native task programs on the configured Linux diagnostic environment, use:

```sh
export HORIZONRSI_GUEST_ROOTS="$HOME/.cache/horizonrsi/bwrap-roots"
.venv/bin/python -m horizonrsi run --task iod-mode-separation --hours 2 --condition native --agent oracle --backend bwrap-diagnostic
.venv/bin/python -m horizonrsi run --task iod-mode-separation --hours 2 --condition native --agent nop --backend bwrap-diagnostic
```

## Build the trial schedule

The [pilot grid](experiments/exp01_scaling/pilot-grid.json) contains 12 independent trials (3 tasks × 2 deadlines × 2 prompts). The [full grid](experiments/exp01_scaling/full-grid.json) contains 60 before replication. Ordering is mixed within each repeat. Generate plans without starting any run:

```sh
python3 experiments/exp01_scaling/plan.py --stage pilot --hours 2 8 --out /tmp/horizon-pilot.json
python3 experiments/exp01_scaling/plan.py --stage formal --repeats 3 --out /tmp/horizon-full.json
```

## Configure a model trial for an approved production backend

The following example targets a host with full Docker resource enforcement. The reference server deployment can validate the transport with a free scripted model. Prepare the terminal tools once for the exact distribution/architecture of the task agent image. For IOD, after the native reference build has populated the matching Bookworm base image:

```sh
sh scripts/stage_agent_tools.sh python:3.12-slim-bookworm .local/iod-tools
```

Configure a versioned OpenAI-compatible chat endpoint in a private copy of [model.example.json](experiments/exp01_scaling/model.example.json). Pin its experiment context and completion limits, the deployment’s hard input-token limit, the compaction threshold, maximum prices per million tokens and per-trial spending ceiling. The relay can bound liability only under these declared tariff and provider-limit assumptions. An invoice-level cutoff requires a provider-side spending limit. Supply its key through the named environment variable. [Native prompt](experiments/exp01_scaling/native.md) · [Iterative research prompt](experiments/exp01_scaling/horizonrsi.md)

```sh
.venv/bin/python -m horizonrsi run --task iod-mode-separation --hours 2 --condition native \
  --agent terminus-2 --repeat 1 --model-config model.local.json --tools-dir .local/iod-tools --output "$HOME/.local/state/horizonrsi/runs" --authorize-paid
```

The host coordinates model inference. The default Docker backend sets both runtime containers to a fixed offline network and checks the network they actually received. The build and the one-time tool staging use a separate networked environment. The receipt records tool-package hashes. A provider serving only a mutable model alias can change its weights without changing the response name. Record available response identifiers and fingerprints and disclose unresolved version uncertainty.

A record, control configuration, exact task diff, Harbor result and available trajectory/artifacts are kept under a new private run directory. Both arms share the host-side model access path and an offline agent workspace. Each task has its own original scientific instructions and hidden verifier. Publish the authoritative reward and its validity, including missing observations. API price ceilings bound planned costs under the supplied tariff; provider-invoiced costs may be unavailable. A full representative paid run and a continuous 24-hour model run remain empirical checks.

## Analyze completed runs

```sh
python3 analysis/scaling.py "$HOME/.local/state/horizonrsi/runs" --metadata results/task_metadata.csv --out results/analysis
# Optional charts require matplotlib in this interpreter.
python3 analysis/scaling.py "$HOME/.local/state/horizonrsi/runs" --metadata results/task_metadata.csv --out results/analysis --plots
python3 analysis/budget.py
```

The analysis separates control configurations, gives the number of trials and scored tasks, outputs cell scores and within-task interactions relative to 2 hours, and plots observed score against time, tokens and cost. Null measurements stay missing. The default analysis reads model experiments only. Time actually used depends on the agent's stopping decision, so the randomized budget contrast carries the causal interpretation.

## License

HorizonRSI's own code is available under [MIT](LICENSE). Task metadata and upstream components are attributed in [Third-party notices](THIRD_PARTY_NOTICES.md). Individual datasets retain their original terms. Large images, upstream solutions, credentials, trial working trees and raw traces are excluded from this repository.
