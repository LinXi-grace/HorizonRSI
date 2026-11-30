#!/usr/bin/env bash
# Run from any directory. Public sources only. No image builds or model calls.
set -euo pipefail
root=$(cd "$(dirname "$0")/.." && pwd)
python_bin=${PYTHON_BIN:-python3.12}
harbor_commit=96c86af3bc6d7e92f21fc771d21273be4714c8e9
tbs_commit=50cbed2961c727f85e5af38b0e4fb6b00a28eff0
mkdir -p "$root/.upstream"
fetch_checkout() {
    local name=$1 commit=$2 target="$root/.upstream/$1"
    if [[ -e "$target" ]]; then
        if [[ "$(git -C "$target" rev-parse HEAD)" != "$commit" ]]; then
            echo "Unexpected revision in $target; use a fresh project directory." >&2
            return 1
        fi
        if [[ -n "$(git -C "$target" status --porcelain --untracked-files=no)" ]]; then
            echo "Tracked upstream files differ in $target." >&2
            return 1
        fi
        return
    fi
    local staging
    staging=$(mktemp -d "$root/.upstream/$name-fetch.XXXXXX")
    git init -q "$staging"
    git -C "$staging" remote add origin "https://github.com/harbor-framework/$name.git"
    if [[ "$name" == "terminal-bench-science" ]]; then
        git -C "$staging" config core.sparseCheckout true
        mkdir -p "$staging/.git/info"
        cp "$root/experiments/exp01_scaling/upstream.sparse" "$staging/.git/info/sparse-checkout"
        git -C "$staging" config remote.origin.promisor true
        git -C "$staging" config remote.origin.partialclonefilter blob:none
        git -C "$staging" fetch --depth 1 --filter=blob:none origin "$commit"
    else
        git -C "$staging" fetch --depth 1 origin "$commit"
    fi
    git -C "$staging" checkout -q --detach "$commit"
    mv "$staging" "$target"
}
fetch_checkout terminal-bench-science "$tbs_commit"
fetch_checkout harbor "$harbor_commit"
"$python_bin" -m venv "$root/.venv"
"$root/.venv/bin/python" -m pip install --no-cache-dir 'harbor==0.27.0'
"$root/.venv/bin/python" -m pip check
"$root/.venv/bin/harbor" --version
