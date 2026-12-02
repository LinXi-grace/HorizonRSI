# HorizonRSI

**How much of doing science can an agent learn by doing science?**

In our lab, a question about virtual cells kept coming up: would adding chromatin accessibility measurements help predict how cells respond to a perturbation? On paper the idea made sense. RNA measures expression, ATAC measures accessibility, and a model could use both. In my own experiments, adding ATAC often made predictions worse. Even deciding whether it helped took work. A method could look promising on one perturbation metric and lose its advantage on another.

I used to think of this kind of judgment as something a good researcher just had. But when I think about how I acquired it, I remember specific experiments: which combinations of data looked right and went wrong, which apparent gains disappeared when I changed the metric, and which simple models stayed competitive. Those experiences changed what I tried first the next time I started a project.

That was the inspiration for HorizonRSI. If a scientific agent spends time doing research in a small domain, **does its next encounter with a new dataset look any different?** Does it run a check it would otherwise have skipped? Does it carry forward a method after the conditions that made it useful have changed?

## Learning through a sequence of studies

HorizonRSI gives an agent a related dataset and room to explore. It can try methods, inspect their failures, and decide what to write down. A fresh session then receives the next task and the files the agent chose to carry forward. The comparison starts fresh on the same task with the same solve budget and an empty handoff. The model weights stay fixed and the final grader runs independently.

The harness makes these studies observable. It isolates the workspaces, freezes what crosses between sessions, and records the decisions and artifacts that led to the final submission. That lets us follow a scientific choice from the moment it was made to the result it produced. [Protocol](experiments/exp02_domain_experience/README.md) · [Harbor runtime](horizonrsi/domain_runtime.py)

## Case studies

### Separating the Indian Ocean Dipole from ENSO

The exploration session investigated lagged relationships in Pacific observations. When the agent saw the Indian Ocean target, it read its earlier notes and decided to work directly with the new sea-surface-temperature field and Niño index. During the solve it examined lagged correlations in the residuals and compared ways to estimate the ENSO contribution.

In the paired 8-hour runs, the winter-transition error fell from **0.627 to 0.395** after exploration, toward the verifier cutoff of **0.381**. Both submissions received the same binary reward. A separate 2-hour direct run reached **0.387**. I find this case interesting because the trajectory shows how different estimates emerged, and the continuous error lets us see a difference that the final verdict alone hides.

### Carrying methods across heartbeat datasets

For the ECG pilot, the agent alternated between exploring ECG5000 and solving tasks on separate UCR datasets. Each exploration stage had 15 minutes and each solve stage had 20. The cold starts used the same task splits and solve times. One question followed the agent from dataset to dataset: **how should it represent a short waveform when labeled examples are scarce?**

| Task | Cold start | With prior research |
|---|---:|---:|
| ECG200 | 88/100 | **90/100** |
| ECGFiveDays | 853/861 | **856/861** |

By ECGFiveDays, the agent could draw on notes and code from both exploration and earlier solves. These are individual runs, and the margins are small. The setup gives us a way to inspect what the agent reused and relate it to a prediction on a new dataset.

## Inspect the project

- [Experiment protocol](experiments/exp02_domain_experience/README.md) and [runtime guide](experiments/exp02_domain_experience/runtime.md)
- [Pilot records](results/pilot/README.md) and [中文研究摘要](docs/pilot.zh.md)
- [Initial time-budget study](docs/protocol.md) and [task inventory](results/task_metadata.csv)

Rebuild the pilot tables locally with `python3 analysis/pilot_report.py`. To inspect the harness and run its tests:

```sh
bash scripts/bootstrap.sh
.venv/bin/python -m horizonrsi --help
.venv/bin/python -m unittest discover -s tests -v
```

The standard backend uses Docker with Compose. See [environment details](docs/environment.md), the [upstream version map](results/upstream_task_versions.csv), and [third-party notices](THIRD_PARTY_NOTICES.md). HorizonRSI code is released under the [MIT license](LICENSE).
