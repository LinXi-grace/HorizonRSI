# HorizonRSI

**A scientific-agent harness for measuring experience transfer.** Can an agent reuse what it learned during an exploratory study when it faces a new dataset and cannot query the final grader?

HorizonRSI runs an exploration session, freezes the files the agent leaves behind, and starts an independent solve session. A matched cold start receives the same target and solve budget. A separate evaluator scores each submission. The model weights stay fixed.

[Experiment protocol](experiments/exp02_domain_experience/README.md) · [Runtime implementation](horizonrsi/domain_runtime.py) · [研究摘要（中文）](docs/pilot.zh.md)

## From research experience to measurable decisions

1. **Explore.** Give the agent a related dataset and a reading library so it can formulate questions and test methods.
2. **Carry experience forward.** Save the notes, code, or analysis artifacts the agent chooses to leave behind. Start a fresh Harbor session with a frozen handoff.
3. **Evaluate independently.** Hold the solve budget constant across conditions, keep the final score outside the agent loop, and inspect both the submitted artifact and the continuous measurements behind the verdict.

The implementation covers reproducible task setup, native-verifier controls, session isolation, and artifact collection. The protocol describes additional time-matched controls for future study. The examples below use the comparisons actually run.

## Selected pilot case studies

These examples were selected because the exploration condition improved on the displayed comparison. Each comparison is one run per condition. They illustrate where to look for transfer when auditing a scientific agent.

| Scientific task | Direct solve | Prior exploration | What changed |
|---|---:|---:|---|
| **Indian Ocean Dipole mode separation** | 0.627 | **0.395** | Winter-transition ENSO component NRMSE decreased by 37%. Both runs had an 8-hour solve limit. |
| **ECG200 beat classification** | 88/100 | **90/100** | Two additional traces classified correctly with the same 20-minute solve limit. |
| **ECGFiveDays beat classification** | 853/861 | **856/861** | Three additional traces classified correctly after the multi-task exploration and solve sequence, with the same 20-minute solve limit. |

**Science case study.** In the Indian Ocean task, the agent read a handoff from an earlier study of lagged relationships in Pacific observations. The target session used its own data to examine residual lagged correlations and compare temporal filters. All four reported out-of-threshold errors fell relative to the direct 8-hour run. The winter-transition error approached the original 0.381 cutoff. Both runs earned the same binary reward, and a separate 2-hour direct run achieved a similar error of 0.387. The trajectory helps formulate a transfer hypothesis. The comparison alone leaves its cause unresolved.

**Measurement case study.** The ECG sequence alternated 15-minute exploration stages and 20-minute solve stages. Each cold-start task used the same data split and 20-minute solve budget. The third task could also inherit files from earlier solved tasks, so its comparison concerns cumulative experience. The absolute differences are small, and the public headline values are pilot observations.

## Inspect or reproduce

- **Audit the results.** Run `python3 analysis/pilot_report.py` from the repository root to regenerate the aggregate tables without model calls. [Pilot record](results/pilot/README.md)
- **Inspect the harness.** Follow the trial lifecycle and workspace handoff, then read the constraints on the reference deployment. [Harness](docs/harness.md) · [Domain runtime](experiments/exp02_domain_experience/runtime.md) · [Reference deployment](docs/reference-server.md)
- **Inspect the budget design.** The initial experiment studies independent wall-clock deadlines and iteration guidance on Terminal-Bench-Science. [Scaling protocol](docs/protocol.md) · [Task inventory](results/task_metadata.csv)

```sh
bash scripts/bootstrap.sh
.venv/bin/python -m horizonrsi --help
.venv/bin/python -m unittest discover -s tests -v
```

The repository pins Terminal-Bench-Science at `50cbed2961c727f85e5af38b0e4fb6b00a28eff0` and Harbor v0.27.0. The standard backend uses Docker with Compose. [Environment details](docs/environment.md) · [Version map](results/upstream_task_versions.csv)

HorizonRSI code is released under the [MIT license](LICENSE). See [third-party notices](THIRD_PARTY_NOTICES.md) for upstream code and data attribution.
