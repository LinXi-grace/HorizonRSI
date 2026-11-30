#!/bin/sh
# Fetch packages matching the agent image's Debian version and architecture.
# Uses an ephemeral staging container; the evaluated task remains offline.
set -eu
if [ "$#" -ne 2 ]; then
    echo "usage: sh scripts/stage_agent_tools.sh LOCAL_DEBIAN_IMAGE PACKAGE_CACHE" >&2
    exit 2
fi
image=$1
mkdir -p "$2"
dest=$(cd "$2" && pwd)
# Reuse a partial download only with the same base image.
identity=$(docker image inspect --format '{{.Id}}' "$image")
if [ -f "$dest/.image-id" ] && [ "$(cat "$dest/.image-id")" != "$identity" ]; then
    echo "Package cache was prepared for another image" >&2; exit 2
fi
printf '%s\n' "$identity" > "$dest/.image-id"
docker run --rm --pull never --cpus 1 --memory 512m \
    --entrypoint /bin/sh --mount "type=bind,source=$dest,target=/packages" "$image" -eu -c '
    apt-get update -o Acquire::Retries=2 -o Acquire::http::Timeout=15
    apt-get -y --download-only --no-install-recommends \
        -o Dir::Cache::archives=/packages install tmux asciinema
    for package in tmux asciinema; do
        if ! ls /packages/"$package"_*.deb >/dev/null 2>&1; then
            cd /packages && apt-get download "$package"
        fi
    done
    cd /packages && sha256sum ./*.deb > SHA256SUMS && cat SHA256SUMS
    '
