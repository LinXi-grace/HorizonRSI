"""Fixed networking for single-service Harbor 0.27 Docker environments."""
import asyncio
import json
from pathlib import Path

from harbor.environments.docker import COMPOSE_NO_NETWORK_PATH
from harbor.environments.docker.docker import DockerEnvironment
from harbor.models.task.config import NetworkMode, NetworkPolicy


class OfflineDockerEnvironment(DockerEnvironment):
    """Run each simple environment with one immutable public or offline policy."""

    def __init__(self, *, network_policy=None, phase_network_policies=(), **kwargs):
        policy = network_policy or NetworkPolicy(network_mode=NetworkMode.PUBLIC)
        phases = tuple(phase_network_policies or ())
        if policy.network_mode == NetworkMode.ALLOWLIST or any(p != policy for p in phases):
            raise ValueError("This Docker backend requires one fixed public or offline policy per container.")
        self._static_offline = policy.network_mode == NetworkMode.NO_NETWORK
        if self._static_offline:
            folder = Path(kwargs["environment_dir"])
            if (folder / "docker-compose.yaml").exists() or kwargs.get("extra_docker_compose"):
                raise ValueError("Offline mode supports single-service Dockerfiles without Compose overrides.")
            if kwargs.get("stream"):
                raise ValueError("Offline mode does not support streaming.")
        super().__init__(network_policy=policy, phase_network_policies=phases, **kwargs)

    @staticmethod
    def _requires_egress_control(**kwargs):
        # The immutable network is set at creation. No dynamic egress sidecar.
        return False

    @property
    def capabilities(self):
        return super().capabilities.model_copy(update={"disable_internet": True,
                                                         "dynamic_network_policy": False,
                                                         "stream": False})

    @property
    def _docker_compose_paths(self):
        paths = super()._docker_compose_paths
        if self._static_offline:
            paths.append(COMPOSE_NO_NETWORK_PATH)
        return paths

    async def start(self, force_build):
        await super().start(force_build)
        if self._static_offline:
            running = await self._run_docker_compose_command(["ps", "-q", "main"])
            cid = (running.stdout or "").strip()
            process = await asyncio.create_subprocess_exec(
                *self._engine_cmd("inspect", "--format",
                                  "{{json .HostConfig.NetworkMode}} {{json .NetworkSettings.Networks}}", cid),
                stdout=asyncio.subprocess.PIPE,
            )
            output, _ = await process.communicate()
            mode, _, networks = output.decode().strip().partition(" ")
            if process.returncode or mode != '"none"' or set(json.loads(networks)) != {"none"}:
                raise RuntimeError("Docker did not attach the main container exclusively to the none network.")
