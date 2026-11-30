# Target-server OCI diagnostic

The target is `reference-linux`, an Ubuntu 20.04 x86-64 host. CPython 3.12.16 and Harbor 0.27.0 passed the CLI and dependency checks. The Git-verified TBS tree contains 96 task directories. The remote grid preflight constructed every one of the 60 configured cells and checked its grader. [Server grid receipt](../results/server/grid_preflight.json) · [Dependency snapshot](harbor-server-linux-amd64-py312.txt)

The server has no Docker daemon, user-accessible KVM, or system Podman. A project-private Podman 5.6.2 distribution was obtained from its upstream publisher, checked against the release's SHA-256 and unpacked under `.runtime`. No privileged daemon or system service was installed. Standard rootless initialization cannot map subordinate IDs because the host lacks `newuidmap` and `newgidmap`. A single-UID user namespace could run OCI workloads with private mounts, a private devpts, vfs image storage, no network and all capabilities dropped. Rootless Podman reported zero delegated cgroup controllers. A transient user systemd unit accepted a 64 MiB request but the actual kernel memory limit remained 9223372036854771712 bytes. The volume housing the checkout is a fuseblk volume with permissive mode bits. Private keys or sensitive traces require a protected Unix filesystem. [Fixed Podman release](https://github.com/mgoltzsche/podman-static/releases/tag/v5.6.2)

For the IOD climate task, an unmodified Dockerfile build reached its package-installation command and failed at a supplemental-groups system call in the single-ID namespace. For the diagnostic, each OCI process started from the upstream Dockerfile's official Python base. Public wheels for its exact declared packages were staged at a read-only path in each container. The Oracle and verifier ran as separate OCI processes with their respective filesystem inputs. The scientific scripts and native grader came directly from the pinned task tree. The Oracle produced a submission in 23.31 s. The separate verifier returned 1 in 2.04 s and an empty control returned 0 in 2.19 s. Times exclude OCI startup. The measured jobs had CPU affinity 0,1, no GPU, and a 4 GiB per-process address-space limit. These runs do not establish aggregate memory enforcement or full Harbor-native Dockerfile equivalence. [Receipts, input hashes and image identifier](../results/server/iod_oci_diagnostic.json)

The following command repeats the diagnostic with the installed project-local runtime, its cached image and staged packages:

```sh
bash scripts/replay_server_iod_oci.sh
```

The local engine wrapper is at `.runtime/engine/podman.sh`. Replenish the isolated VFS store with the recorded Python image digest after a server cleanup of the temporary store. The runner creates a fresh private output directory for each invocation. Public release keys and model-provider credentials are unnecessary.
