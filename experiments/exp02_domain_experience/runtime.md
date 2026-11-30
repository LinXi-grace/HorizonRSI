# Running the two stages

The controller runs each stage in a new Harbor 0.27.0 trial and a fresh Terminus-2 conversation. During reading and practice the participant sees a field description, the remaining-time interface, an offline shell and the same scientific software. Both can run calculations, including simulations written by the participant. Reading supplies the literature directory. Practice also supplies a directory of independent observations. Research questions, experiments, notes and stopping decisions belong to the participant. There is no score for either experience stage.

The controller imports files during agent setup. The wall-clock deadline starts when agent execution begins. At termination the runner stops guest researcher processes and exports regular files designated by the participant under `/app/handoff` (up to 256 files and 16 MiB in total). An empty handoff is valid. The controller seals a content manifest, verifies it, and imports those files into the independent target session. The target receives a writable copy and the same handoff directory and instruction across conditions. The controller retains the original frozen state. Each target sees the original TBS scientific instruction and original inputs, plus clock and handoff administration. Harbor gives the official verifier a separate guest after the trial, transferring the originally declared deliverables.

## Reference-host setup

The local Linux adapter requires the existing generic `terminus-smoke` root described in [the phase-one fixtures](../../docs/server_fixtures.md). Build the additional lab once on a POSIX volume. Provide the matching NumPy 2.1.3 and SciPy 1.14.1 CPython 3.12 x86_64 wheels. The builder checks both hashes. It also copies the host's `pdftotext` and its shared libraries. The lab includes no evaluated task payload.

```sh
export HORIZONRSI_GUEST_ROOTS="$HOME/.cache/horizonrsi/bwrap-roots"
python scripts/prepare_domain_lab.py --roots "$HORIZONRSI_GUEST_ROOTS" --wheelhouse "$NUMERIC_WHEEL_DIR"
python -m tests.domain_runtime_smoke --output "$HOME/.cache/horizonrsi/exp02-check-01"
```

Use the installed Harbor project environment and a new private output path for the smoke test. It drives the actual coding agent through a scripted, local-only OpenAI-compatible service. The practice stage computes a known statistic, the reading stage checks visibility, and both pilot target trials read the transferred record in a new guest. The checks also establish that a file deliberately left outside the handoff and the study literature are absent from the target. The target submissions omit scientific answers, so a zero from each native verifier is the expected negative control.

The reference Linux backend enforces process affinity, per-process address-space limits, and separate filesystem, network, user and PID namespaces. Whole-trial aggregate memory enforcement requires a suitable container backend. Installations with Docker can request the existing `offline-docker` backend. Its domain-lab Dockerfile uses a pinned base digest and pinned Python scientific packages. Debian build packages depend on the build-time apt archive. The [published runtime checks](../../results/exp02/runtime-smoke.json) use the Linux namespace backend. Both phases use the same inference configuration, tool API and context policy. The practice lab has 2 CPUs and 4 GiB; the target retains its published task-specific resource request.

The file ledger tracks observed token use and, where available, provider-reported cost. Additional price-based bounds are estimates. The local synthetic endpoint has known cost zero. Researchers should distinguish these transport controls from real-model performance.
