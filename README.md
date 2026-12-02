# HorizonRSI · Learning to Do Science by Doing Science

A laboratory starting its second virtual-cell study has something it lacked at the start of its first. It knows which baseline was surprisingly hard to beat, which promising gain vanished under a different metric, and which experiment it would run first if it had to start again. **Can a scientific agent acquire that kind of judgment between projects, with its model weights fixed?**

HorizonRSI studies this question by giving an agent time to investigate a small scientific domain before it sees its next task. The agent chooses what to investigate and what to save. A fresh session inherits its files and tackles a new dataset. We can then trace a particular decision from an earlier experiment to a later submission, and compare that submission with a cold start on the same task.

![Experimental design and an ECG case. Domain practice produces a frozen handoff for a fresh solve session. A second session starts empty. On ECG200 the sessions agreed on 96 of 100 heartbeats.](docs/figures/experience-transfer.svg)

**Figure 1. How experience crosses from one study to the next.** A shows the paired experiment. B follows one handoff from ECG5000 to ECG200. Each mark represents one test heartbeat, grouped by outcome. Both sessions had 20 minutes to solve ECG200. [Case records](results/pilot/case-records.md)

## Where the question comes from

Consider a lab predicting how a cell will respond to a perturbation. RNA measurements tell us which transcripts are abundant. Chromatin accessibility (ATAC) offers a second view of its regulatory state. There is a good biological reason to measure both. There is also a good reason to spend the next afternoon fitting an RNA-only baseline. In the experiments that motivated this project, adding ATAC sometimes *reduced* predictive accuracy. The decision facing the next researcher is concrete. On a new dataset, what comparison would convince them that the extra measurement helps?

The choice of model poses much the same problem. A researcher can make a plausible case for a large pretrained model. Yet a systematic comparison of perturbation predictors found that simple linear baselines held up against the deep models tested. Even the meaning of a good prediction depends on the metric. A model can recover a response shared by many perturbations and still struggle to say which perturbation produced it. [Ahlmann-Eltze et al., *Nature Methods*](https://www.nature.com/articles/s41592-025-02772-6) · [Systema, *Nature Biotechnology*](https://www.nature.com/articles/s41587-025-02777-8)

Papers document what worked under the conditions their authors studied. They rarely preserve every failed comparison that taught a lab what to check next. At a research frontier, some of that experience may also postdate an agent’s training. Reading can suggest a baseline worth trying. Fitting it, discovering where it fails, and recording the conditions gives a future researcher something they can test again. HorizonRSI asks whether that record changes what an agent does when the dataset changes.

## Experimental design

We give DeepSeek Flash a terminal, a workspace, and independent data from the target domain. During practice the agent can read the available material, pose a question, write code, and inspect its own results. The practice workspace withholds the upcoming task and its grader. At the session boundary we freeze the files it chose to carry forward. Those files can include notes, failed experiments, scripts, and fitted models.

Two fresh sessions then receive the same task, tools, and solve-time limit. One receives the handoff. The other starts with an empty directory. An independent evaluator scores both final submissions. Across six Terminal-Bench-Science tasks we ran 24 trials. Each task had direct solves capped at two, four, and eight hours, and a fourth run with up to four hours of practice followed by an eight-hour solve limit. For a closer match between practice and evaluation, we also ran a sequence of heartbeat-classification tasks from the UCR archive. The cases below compare practice with a cold start at equal **solve** time. The full protocol adds two controls. An equal-time reading session tests what hands-on work contributes beyond the literature. Spending the entire budget on the target tests whether practice was a good use of that time. [Protocol](experiments/exp02_domain_experience/README.md) · [Handoff implementation](horizonrsi/domain_handoff.py) · [UCR archive](https://www.cs.ucr.edu/~eamonn/time_series_data_2018/)

## Case studies

### What survived the move to a new heartbeat dataset?

On ECG5000, standardized softmax regression classified **94%** of practice traces correctly. For the rarest class its F1 was only **0.069**. The agent left the fitted model, a table of alternatives, and a note about evaluating rare classes. The ECG200 session opened the note and experiment logs, compared classifiers on the new training split, and chose a three-nearest-neighbor rule on raw waveforms. The cold start independently chose a distance-weighted two-neighbor rule. Both sessions found the same family of methods. Their choices disagreed on just four test heartbeats, three of which the practice run classified correctly.

Later in the sequence, on ECGFiveDays, both sessions found a method that classified all **23 training traces** correctly under leave-one-out validation. One chose nearest neighbors on Fourier magnitudes. The other chose discriminant analysis on smoothed waveforms. With the training scores tied, the held-out predictions show where the two decisions differed.

| Held-out heartbeats correctly classified | Cold start | With prior research |
|---|---:|---:|
| ECG200 | 88 / 100 | **90 / 100** |
| ECGFiveDays | 853 / 861 | **856 / 861** |

Each exploration stage had a 15-minute limit and each solve had 20 minutes. By ECGFiveDays the handoff contained work from earlier solves as well as practice on ECG5000. These are individual paired runs. [Decision records and paired counts](results/pilot/case-records.md) · [All pilot runs and repeats](results/pilot/README.md)

### What does a binary scientific verifier miss?

In a second domain, the agent used Pacific buoy observations to investigate whether wind anomalies precede changes in sea-surface temperature. Its next task was to separate the Indian Ocean Dipole from the influence of El Niño–Southern Oscillation in a synthetic temperature record. The agent read its Pacific report, then estimated the lagged relationship anew on the Indian Ocean data.

Both submissions under the eight-hour solve limit passed **5 of 9** verifier checks and received a binary reward of zero. On the winter-transition diagnostic, normalized root-mean-square error fell from **0.627** in the cold start to **0.395** after practice, close to the **0.381** pass threshold. A separate two-hour direct solve reached **0.387**. The diagnostic reveals a difference the binary score conceals. The shorter run also shows why this pair alone cannot establish a reliable benefit from practice. [Verifier diagnostics](results/pilot/case-records.md#indian-ocean-dipole) · [Task-level scores](results/pilot/tbs.json)

On ECG200, the most interesting thing the agent carried forward may have been the record of *what to compare*. The run log shows that the agent consulted those comparisons and made a fresh choice. Replaying that handoff tests how consistently other sessions use the same record. Repeating the exploration on independent data would let us ask how often an agent writes down something worth carrying forward.

## Reproduce and inspect

Rebuild the full pilot tables from the published counts with Python’s standard library.

```sh
python3 analysis/pilot_report.py
```

The following commands set up the project environment and run the harness tests.

```sh
bash scripts/bootstrap.sh
.venv/bin/python -m horizonrsi --help
.venv/bin/python -m unittest discover -s tests -v
```

[Runtime guide](experiments/exp02_domain_experience/runtime.md) · [Environment](docs/environment.md) · [Initial time-budget study](docs/protocol.md) · [Upstream task versions](results/upstream_task_versions.csv) · [中文研究摘要](docs/pilot.zh.md) · [License](LICENSE) · [Third-party notices](THIRD_PARTY_NOTICES.md)
