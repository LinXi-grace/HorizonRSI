# Task screening and frozen cohort

We screened all 96 active full tasks at TBS commit `50cbed2961c727f85e5af38b0e4fb6b00a28eff0`. The initial release has 70 same-named tasks. The frozen cohort is drawn from this newer checkout. Lite, archived tasks and intentionally broken QA fixtures belong to separate suites. The five domains contain 25 life, 22 mathematical, 20 physical, 15 engineering and 14 earth science tasks. The full published inventory records study membership, domain, and the CPU, memory, storage and time specified by the authors. Detailed task notes are published for the six selected workflows. Fifteen candidates have separate screening decisions and six have measured scientific controls.

The [JSON inventory](../results/task_metadata.json) and [CSV inventory](../results/task_metadata.csv) identify the pinned source. For selected workflows, directory sizes measure bundled files, expert hours come from the authors, and elapsed times come from the diagnostic receipts. Empty measurements indicate missing observations. The public extractor reads resource metadata for the wider cohort and the task descriptions and evaluator metadata for the six selected workflows.

## Target server measurements

The 6 formal candidates all passed the original scientific assertions twice in fresh Linux workspaces. Each listed NOP returned zero. The paid comparison still needs qualification on its target execution and network policy. MRI and variable-star were subsequently checked through the server Harbor lifecycle with the offline backend [in six independent trials](../results/server/mri_star_harbor_bwrap.json). See the [34 per-run CPU receipts](../results/linux_cpu_receipts.json) and [15-task selection record](../results/oracle_screening.json).

| Candidate | Pilot | Workflow | Oracle execution (s) | Verifier (s) | NOP reward |
|---|---|---|---:|---:|---:|
| mri-harmonization | yes | hierarchical model fitting | 3.838, 0.95 | 4.099, 3.638 | 0.0 |
| eeg-erp-recovery |  | physiological signal reconstruction | 24.088, 18.99 | 3.317, 3.14 | 0.0 |
| clinical-metadata-recovery |  | metadata linkage and recovery | 128.325, 127.106 | 2.636, 2.592 | 0.0 |
| variable-star-vetting | yes | time-series classification and estimation | 118.399, 117.551 | 0.569, 0.579 | 0.0 |
| internal-tide-flux |  | component separation | 37.376, 36.892 | 140.952, 143.398 | 0.0 |
| iod-mode-separation | yes | component separation | 20.609, 19.625 | 1.29, 1.248 | 0.0 |

Measurements come from `reference-linux`, two CPU cores per run, separate input and grading filesystems, and no network. The harness invoked upstream `solution/solve.sh`, restored only declared artifacts into a new verifier sandbox, and invoked upstream `tests/test.sh`. Wall time includes sandbox process start, not package installation or staged input transfer. Peak RSS is measured inside the sandbox where available. The early timing wrapper only saw the supervisor, so its RSS is blank. CPU affinity matches the declared two CPUs. The sandbox uses a per-process virtual-address limit of 2 or 4 GiB; a container-wide memory limit has different semantics. Prep, execution, grading, total wall time and outputs are recorded independently. Image build time is unavailable for this CPU path.

Internal tide flux merits separate accounting. The reference implementation computes a public case; the verifier subsequently executes the artifact on additional held-out deployments. Both figures above are actual measurements. Six assertions passed and three privileged process-isolation tests were skipped on the nonroot server sandbox. This task and IOD are HEAD additions. In the variable-star task the upstream reference uses thresholds calibrated on the curated data, emulating human visual checks, performs genuine periodograms, and judges all targets together. Catalog labels can in principle be looked up. The original two-GiB budget failed with shared SciPy 1.15.3; restoring the specified 1.11.4 produced the reported successful outcomes. A failed NOP by itself establishes only that empty output is rejected. The selected tasks have coarse binary native rewards; small science improvements can be invisible until all gates pass.

Two sparse-network assimilation runs reached the 900 s screening cap before producing a solution. Its actual completion time is unknown. It was moved to reserve after the shorter alternate passed its measurements. No paid-model result entered selection. The runner admits only the frozen task IDs. Native target-host qualification is tracked separately in [the frozen manifest](../experiments/exp01_scaling/selection.json).

Other priority tasks and the reasons for deferral appear in [the full shortlist](../results/oracle_screening.json). For example, DAPI registration uses reserved transforms in the Oracle, and several numerical tasks copy the reference implementation during the agent stage. Timing that copy would understate the work done by the applied scientific procedure. Source and verifier behavior are inputs to admission.

## Historical Mac measurements

[IOD](../results/iod_native_receipts.json) and [MRI, EEG and failed attempts](../results/docker_screen_trials.json) preserve earlier ARM Docker/Harbor trials on Mac. IOD and MRI produced repeatable authentic rewards. The EEG environment build failed at the pinned h5py package on arm64. None of these are observations on the current Linux execution server. The configuration of every future paid study must be fixed on that server before use.

## Reproduce the audit

Use `python scripts/screen_tasks.py` from the project root for the static inventory. For the separate Linux scientific measurements, `python scripts/diagnose_oracles.py --help` specifies the public task directory, output location, isolated Python prefix and package trees. On the study server, raw execution/verifier logs, each fresh working directory and hashes are retained in the sibling directory `HorizonRSI_phase1_screen/`. The benchmark checkout and screening workspace must never be mounted wholesale in the participant environment. The final JSON and CSV here join observed screening receipts to the static inventory. Re-run the static extractor into a scratch output directory when only its upstream fields are needed.
