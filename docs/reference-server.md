# HorizonRSI on reference-linux

The reference host ran the six frozen scientific workflows on CPU. Run these checks from your own project checkout.

```sh
.venv/bin/harbor --version
.venv/bin/python -m unittest discover -s tests -v
.venv/bin/python scripts/check_grid.py
```

| Component | Server evidence |
|---|---|
| Host | Ubuntu 20.04 x86-64, 48 logical CPUs, about 566 GiB RAM, RTX 3090 24 GiB. The project data volume had ~121 GiB available during deployment. |
| Coordinator | Project virtual environment with Python 3.12.16 and Harbor 0.27.0. |
| Task screening | Original scientific solve and test programs ran inside separate unprivileged Linux diagnostic runs. All six frozen candidates scored 1 on both Oracle runs and 0 on the NOP control. One task skipped three verifier process-isolation tests. The full published-container environment has stricter requirements. [Task-by-task report](task_screening.md) · [Machine-readable receipts](../results/linux_cpu_receipts.json) |
| Bench version | The chosen TBS snapshot is `50cbed2961c727f85e5af38b0e4fb6b00a28eff0`. The release comparison in the metadata covers all 96 public directories. |
| Detailed records | The public release includes run summaries. Raw task workspaces and verifier logs remain with the original measurements. |

The project data volume is a shared FUSE mount. Run credentials belong in the host environment; use an ext4 directory such as `$HOME/.local/state/horizonrsi/runs` with private permissions for future model workspaces. Set `--output` accordingly. The runtime and tool versions in a receipt must match its named host. Historical macOS results are included separately in the [environment notes](environment.md).

## Results from the project runner on this host

The real Harbor lifecycle ran each of the three pilot tasks (MRI harmonization, variable-star vetting and Indian Ocean Dipole mode separation) in two offline guest environments. For each task, both Oracle runs scored 1 and the empty control scored 0. The reference procedures, measured inputs and final graders came from the pinned benchmark. The per-process address-space limit and process affinity of the unprivileged guest differ from an enforced whole-container memory ceiling. One independent IOD run also passed using rootless Podman and the published base with mounted scientific dependencies. The full upstream image build could not complete its group changes under the available single-UID mapping. [Pilot fixtures and packages](server_fixtures.md) · [MRI and astronomy receipts](../results/server/mri_star_harbor_bwrap.json) · [Server OCI probe and reproduction](server_oci.md)

A scripted OpenAI-compatible service drove the actual Terminus-2 agent through a terminal and a separate verifier. Each successful transport test issued three requests locally. The arithmetic fixture received 1. On real IOD data the scripted response deliberately only inventoried the data; the grader returned 0. A 2-second timeout control preserved the saved answer for grading. All seven unit tests passed. The [server harness receipts](../results/harness/linux.json) include failures and successful retries. The [analysis check](../results/linux_analysis_test.json) used fabricated inputs to test missingness, the interaction contrast, and plot rendering.

## Paid model status

No paid inference was requested for deployment, controls or smoke tests. The 2–24 hour schedule enumerates planned independent model runs. The scientific scaling curve, API expenditure and empirical 24-hour reliability remain unmeasured.
