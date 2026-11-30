#!/usr/bin/env bash
set -euo pipefail
root=$(cd "$(dirname "$0")/.." && pwd)
cd "$root"
e=$root/.runtime/engine
t=$root/.upstream/terminal-bench-science/tasks/earth-sciences/atmospheric-sciences/iod-mode-separation
runtime_store=${HORIZONRSI_PODMAN_STORE:-/tmp/horizonrsi-$(id -u)-podman}
out=$(mktemp -d "$runtime_store/iod-validation.XXXXXXXX")
chmod 700 "$out"
echo "$out" > "$e/latest-iod-diagnostic"
mkdir -p "$out"/{answer,empty,solve,grade,grade-empty}
run=(taskset -c 0,1 "$e/podman.sh" run --rm --pull=never --network=none --cgroups=disabled --user=0 --cap-drop=all --mount=type=bind,src="$runtime_store/pts",dst=/dev/pts -e OPENBLAS_NUM_THREADS=2 -e OMP_NUM_THREADS=2 -e PYTHONDONTWRITEBYTECODE=1 -e PYTHONPATH=/opt/hz-deps -w /app)
base=docker.io/library/python:3.12-slim-bookworm
timer='import json,os,sys,subprocess,time,resource; resource.setrlimit(resource.RLIMIT_AS,(4294967296,4294967296)); start=time.monotonic(); status=subprocess.call(["bash",sys.argv[1]]); print(json.dumps({"seconds":time.monotonic()-start,"script":sys.argv[1],"returncode":status,"cpus":sorted(os.sched_getaffinity(0))}),flush=True); raise SystemExit(status)'
"${run[@]}" -v "$t/environment/data:/app/data:ro" -v "$t/solution:/solution:ro" -v "$e/iod-deps/agent:/opt/hz-deps:ro" -v "$out/answer:/app/results" "$base" python -c "$timer" /solution/solve.sh > "$out/solve/log" 2>&1
for phase in grade grade-empty; do
    answers=$out/answer
    if [[ "$phase" == grade-empty ]]; then answers=$out/empty; fi
    "${run[@]}" -v "$t/tests:/tests:ro" -v "$answers:/app/results:ro" -v "$e/iod-deps/verifier:/opt/hz-deps:ro" -v "$out/$phase:/logs/verifier" "$base" python -c "$timer" /tests/test.sh > "$out/$phase/log" 2>&1
    tail -1 "$out/$phase/log"
    cat "$out/$phase/reward.txt"
done
tail -1 "$out/solve/log"
