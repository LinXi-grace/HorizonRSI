# Scientific guest fixtures on the reference server

Harbor's isolated server adapter consumes read-only roots at `$HOME/.cache/horizonrsi/bwrap-roots/<task>/<role>`. The build uses local ext4 for POSIX ownership, symlinks and hardlinks. The shared research volume stores the project and package receipts. The initial four role roots were built for `terminus-smoke` and `iod-mode-separation`. They occupy 397 MiB together.

The IOD agent root contains the upstream public `environment/data`, NumPy 2.1.3 and SciPy 1.14.1. Its `/tests` and `/solution` are empty. The dedicated verifier root has TBS's tests, NumPy 2.1.3, pytest 8.4.1 and pytest-json-ctrf 0.3.5. Each root also has CPython 3.12.16, tmux 3.0a, asciinema 2.4.0, GNU tar, BusyBox, selected utilities, the host's shared-library dependencies and UTF-8 locale. The guest contains a generated two-user passwd file and no copies of host credentials, shell startup files, calendar data or projects. The parent should supply writable private mounts for research output, `HOME=/root`, `LC_ALL=C.UTF-8`, and `PATH=/usr/bin:/bin`. A guest root is a dependency of the server adapter. Container isolation must also be verified by launching the adapter.

These fixtures preserve the task instructions, measured input, reference procedure, scientific package versions and verifier. They use selected Ubuntu-host ELF binaries and a standalone CPython distribution while the published Dockerfile uses a Debian Python image. The execution backend, ABI and isolation implementation should be kept fixed within any budget comparison and explicitly reported with results. The [package hashes](../results/server_fixture_build.json) record the exact numerical and CLI wheels used here.

The following command reproduces the roots on this server, writing to a fresh destination. Set `DEST` to a new POSIX directory and run from the project root. Set `NUMERIC_WHEEL_DIR` to the directory containing the saved NumPy 2.1.3 and SciPy 1.14.1 wheels and `PYTHON_PREFIX` to the Linux CPython installation prefix.

```sh
python3 scripts/prepare_bwrap_fixture.py \
  --roots "$DEST" \
  --tools "$PWD/.runtime/fixture-wheels" \
  --numeric "$NUMERIC_WHEEL_DIR" \
  --python-prefix "$PYTHON_PREFIX" \
  --iod "$PWD/.upstream/terminal-bench-science/tasks/earth-sciences/atmospheric-sciences/iod-mode-separation"
```

A clean-namespace probe launched tmux, asciinema and Python in all four roots, verified NumPy/SciPy in the IOD agent and pytest in its verifier, and checked that the agent's test directory is empty. Scientific and isolation trial receipts are recorded separately.

## MRI and variable-star Pilot roots

Two additional task pairs use the same fixed base. All eight role roots take approximately 1 GiB combined. MRI uses its public training/development tables and starter scoring files, NumPy 1.26.4, and the published tests with pytest 8.4.1. The variable-star guest includes the original 100-target input set, two separately locked dependency sets, NumPy 1.26.4 and SciPy 1.11.4. It uses the server's clean Node executable at 22.19.0 and CPython 3.12.16, differing from the agent Dockerfile's Node 22.14.0 and Python 3.11. The original scientific package versions are fixed; every wheel hash is in the [two-task manifest](../results/server/mri_star_guest_packages.json). The adapter copies each guest's public files into writable, trial-private working directories. The agent tests directory is empty.

To reconstruct, use the two variable-star requirements.lock files with pip download --only-binary=:all: --no-deps, saving the environment and tests wheelhouses under .runtime/star-wheels-environment and .runtime/star-wheels-tests respectively. Place the indicated MRI NumPy wheel in the existing sibling HorizonRSI_phase1_screen directory. Run scripts/prepare_pilot_roots.py with --project, --roots (existing fixtures root), and --node (the optional standalone Node binary).

Through the study's actual Harbor CLI, both tasks obtained two successful Oracle rewards of one and an empty-submission reward of zero. All six runs used independent writable workspaces and original TBS verifiers. Public research time, setup, and verification are separately recorded. This acceptance concerns the offline diagnostic backend. [Server trial records](../results/server/mri_star_harbor_bwrap.json)
