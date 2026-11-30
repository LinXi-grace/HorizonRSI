# Experiment 01 • Budget-aware long-horizon scaling

## Intervention and estimand

The experimental unit is one cold agent start on one frozen task. Assign an announced wall-clock allowance of 2, 4, 8, 16 or 24 hours and one of two instructions. Native retains the original scientific task with the new clock. HorizonRSI adds one common paragraph set encouraging evidence-driven revision, optional notes and autonomous stopping. Both arms can query time, write notes, run their own checks and finish early. They see the same inputs. Neither receives the final verifier's score. Each budget is a separate run. A saved intermediate version belongs to its originating run.

The primary observation is the native verifier reward on the artifact handed in or left at the deadline. A task with a binary reward contributes a pass indicator. Retain the full reward dictionary on tasks with multiple components. Freeze the scalar or aggregation rule for those tasks before running any paid trial. Use task-level results whenever reward scales differ. The public TBS tasks measure specified scientific workflows. Generalization to self-selected research projects or adaptation across tasks requires separate evidence.

The primary comparison is the change in the effect of guidance with more allotted time. For each task compute
`[HorizonRSI(24h) − HorizonRSI(2h)] − [Native(24h) − Native(2h)]`, averaging replicates within each cell first. Display all five budgets, each arm's scores and the underlying task-level values. Intermediate contrasts show the shape of the effect. Six purposively selected tasks do not justify a population-wide scaling law. Truncated pilots measure feasibility and have no 24-hour interaction estimate.

## Assignment and exposure

Freeze the task commit, candidate roles, exact agent and model deployment, context policy and size, maximum output, sampling controls, resource allocations, cost ceiling, network access and verifier. Schedule the conditions for each task/repeat in a reproducible mixed order to reduce confounding by endpoint load and provider changes. Each attempt has a fresh environment, job ID and output directory. A repeated seed label identifies the block, not a promise that an external API is deterministic. Keep slot concurrency and hardware fixed within matched comparisons. Do not transfer notes across runs.

The allowance covers inference, network queueing, commands, experiments and time spent idle during agent execution. Track actual start and end at the Harbor agent phase. Environment/build, installation and verifier timings are separate. On timeout, score only the preserved state available when work stops. The agent cannot continue compute or access the grader during that handoff. Before any paid execution on a new backend, check this boundary with a benign delayed write, in addition to ordinary submit, clock alignment, offline access and clean mounts. A cap below typical usage can censor a long condition. Publish how often this occurs per arm and budget.

## Outcome accounting

Keep early voluntary termination, timeouts, cost stops, model failures, verifier failures and infrastructure errors visible. A verifier-issued zero is observed data. An unavailable score is missing. Report planned, started, scored and failed denominators. Only compare complete task cells or explicitly report which were lost. Do not retry selectively based on score. Log any infrastructure retry alongside the original failure and designate one analysis attempt before unblinding. The analysis command refuses duplicate cells. Keep protocol smoke, Oracle and NOP runs outside science plots.

Average replicates within tasks, then weight tasks equally for the aggregate score. Report individual tasks and domains and list missing observations. Time used, tokens and spend are post-treatment descriptors: longer actual runtime can reflect a harder task or a slower endpoint. Use randomized *allocated* time for the budget comparison. Report observed prompt tokens per request with their observation times where exposed; jumps alone cannot identify context compaction. Preserve unknown measurements as missing. With sufficient repeats, resample whole task blocks for sensitivity and inspect the individual pairwise contrasts. A single repeat per cell supports a descriptive pilot.

## Auditing research iterations

When a trace exists, annotate a small contiguous sequence with three links: a concrete scientific decision, a new observable result, and the subsequent retained or revised action. A note, tool call or elapsed hour by itself does not demonstrate scientific learning. Both conditions retain the same workspace, so their difference estimates the effect of the complete instruction at a given budget. This first experiment cannot isolate memory, rule out extra independent attempts as a mechanism, or establish recursive improvements to the agent itself.

## Costs

The following planning scenario uses the token throughput of two previous local scientific-agent trials, at full time utilization. Q consumed 35.35M input and 0.60M output tokens in 10.86 hours; QM consumed 32.41M input and 0.45M output tokens in 11.69 hours. Their cache counts are encoded separately in the script. These used another tasks/harness combination and place no upper bound on new consumption. Dollar assumptions are illustrative per million tokens: USD 1 uncached input, USD 0.10 cached input and USD 2 output. They are not provider quotes. Replace them with the chosen endpoint tariff and measure pilot utilization before budgeting the large grid.

| Design | Trials | Allocated hours | Total tokens, millions | API USD |
|---|---:|---:|---:|---:|
| pilot 2h | 6 | 12 | 33.7–39.7 | 19.83–24.48 |
| pilot 2h and 8h | 12 | 60 | 168.6–198.6 | 99.14–122.40 |
| full grid x1 | 60 | 648 | 1,820.7–2,144.8 | 1,070.70–1,321.94 |
| full grid x3 | 180 | 1944 | 5,462.0–6,434.3 | 3,212.09–3,965.83 |

The 648-hour design is 27 days at full utilization in one slot. Two slots would take at least 324 hours of agent time at full utilization, plus setup, verification and scheduling. Early termination reduces actual spend. A three-task, two-budget pilot already gives six paired comparisons. Every estimate excludes verifier compute, storage and any hosted infrastructure fee. The current validation uses no paid model or paid compute.

```sh
python3 analysis/budget.py --uncached 1 --cached 0.1 --output 2 --utilization 1
python3 analysis/scaling.py runs --out results/analysis --plots
```
