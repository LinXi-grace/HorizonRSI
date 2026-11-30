"""Linux-only diagnostic Harbor backend for reviewed, pre-staged guest roots."""
import asyncio
import io
import json
import os
from pathlib import Path
import shlex
import signal
import shutil
import tarfile
import tempfile

from harbor.environments.base import BaseEnvironment, ExecResult
from harbor.environments.capabilities import EnvironmentCapabilities
from harbor.models.task.config import NetworkMode


class BwrapEnvironment(BaseEnvironment):
    @staticmethod
    def type():
        return "horizon-bwrap"

    @property
    def capabilities(self):
        return EnvironmentCapabilities(disable_internet=True)

    def _validate_definition(self):
        if self.task_env_config.gpus or self._host_mounts or self.extra_docker_compose_paths:
            raise ValueError("Diagnostic namespaces support single-service CPU tasks without host mounts")
        if self.network_policy.network_mode != NetworkMode.NO_NETWORK:
            raise ValueError("Diagnostic namespaces require offline operation")
        role = "verifier" if "__verifier" in self.session_id else "agent"
        reviewed = {"domain-lab", "arithmetic-smoke", "terminus-smoke", "iod-mode-separation", "variable-star-vetting", "mri-harmonization"}
        if self.environment_name not in reviewed:
            raise ValueError("No reviewed diagnostic root for this task")
        self.guest = (Path(os.environ["HORIZONRSI_GUEST_ROOTS"]) / ("terminus-smoke" if self.environment_name == "arithmetic-smoke" else self.environment_name) / role).resolve(strict=True)
        dockerfile = self.environment_dir/"Dockerfile"
        self.workdir = "/app"
        if dockerfile.is_file():
            for line in dockerfile.read_text().splitlines():
                if line.strip().lower().startswith("workdir "):
                    workdir = line.strip().split(maxsplit=1)[1]
                    if not workdir.startswith("/") or "$" in workdir:
                        raise ValueError("Unsupported WORKDIR in diagnostic guest")
                    self.workdir = workdir
        self.instance = None
        self.pidfd = None
        self.temp = None
        self.pid = None
        self.ns_handles = {}

    async def start(self, force_build):
        # The provided guest root is public system tools plus scoped task material.
        # A separate temporary /app, /tests, /solution and /logs per guest separates roles.
        self.temp = tempfile.TemporaryDirectory(prefix="horizon-ns-")
        base = Path(self.temp.name)
        args = ["bwrap","--unshare-all","--uid","0","--gid","0","--die-with-parent",
                "--new-session","--ro-bind",str(self.guest),"/","--proc","/proc","--dev","/dev",
                "--tmpfs","/tmp","--tmpfs","/run"]
        for name in ("app","root","tests","solution","logs","artifacts"):
            target = base/name
            if (self.guest/name).is_dir():
                shutil.copytree(self.guest/name,target,symlinks=True)
            else:
                target.mkdir()
            args.extend(["--bind",str(target),"/"+name])
        status = base/"status"
        with status.open("w") as writer:
            args.extend(["--chdir","/app","--info-fd",str(writer.fileno()),"--",
                         "/usr/bin/busybox","sleep","604800"])
            self.instance = await asyncio.create_subprocess_exec(*args,pass_fds=(writer.fileno(),),
                               env={"PATH":"/usr/bin:/bin","LANG":"C"},stderr=asyncio.subprocess.PIPE)
        async with asyncio.timeout(10):
            while not status.stat().st_size:
                if self.instance.returncode is not None:
                    raise RuntimeError((await self.instance.stderr.read()).decode(errors="replace"))
                await asyncio.sleep(.02)
        self.pid = json.loads(status.read_text())["child-pid"]
        try:
            self.pidfd = os.pidfd_open(self.pid)
        except ProcessLookupError:
            raise RuntimeError((await self.instance.stderr.read()).decode(errors="replace")) from None
        for ns in ("user","mnt","pid","ipc","uts","net"):
            self.ns_handles[ns] = os.open(f"/proc/{self.pid}/ns/{ns}",os.O_RDONLY)
        self.ns_handles["root"] = os.open(f"/proc/{self.pid}/root",os.O_PATH)
        if os.path.samefile(self.ns_handles["root"],"/") or any(
            os.path.samefile(self.ns_handles[ns],f"/proc/self/ns/{ns}") for ns in ("pid","mnt","net","user")
        ):
            raise RuntimeError("Refusing to enter a guest that shares the host root or namespaces")

        # Some kernels only finish mount setup after reporting the namespace PID.
        # The private staging directory must be invisible inside the guest.
        hidden_host_dir = shlex.quote(str(base))
        for _ in range(35):
            probe = await self.exec(
                f"test -f /proc/net/dev && test ! -e {hidden_host_dir} && "
                "mkdir -p /logs/agent /logs/verifier /logs/artifacts", cwd="/",
            )
            if probe.return_code == 0:
                break
            await asyncio.sleep(.04)
        else:
            raise RuntimeError("Could not enter the isolated guest")
        probe = await self.exec("/usr/bin/busybox cat /proc/net/dev")
        devices = {l.split(":")[0].strip() for l in (probe.stdout or "").splitlines() if ":" in l}
        if devices != {"lo"}:
            raise RuntimeError("The guest must have exactly its loopback interface")

    async def stop(self, delete):
        if self.pidfd is not None:
            try:
                signal.pidfd_send_signal(self.pidfd,signal.SIGKILL)
            except ProcessLookupError:
                pass
            os.close(self.pidfd)
            self.pidfd = None
        if self.instance and self.instance.returncode is None:
            self.instance.terminate()
            await asyncio.wait_for(self.instance.wait(),10)
        for fd in self.ns_handles.values():
            os.close(fd)
        self.ns_handles.clear()
        if self.temp:
            self.temp.cleanup()

    def _argv(self, command, cwd, env):
        if not self.instance or self.instance.returncode is not None or self.pid is None:
            raise RuntimeError("Guest is not running")
        # prlimit and taskset affect only this subprocess tree, not the host.
        available=sorted(os.sched_getaffinity(0))
        cpus=available[:max(1,int(self.task_env_config.cpus or 1))]
        memory=int(self.task_env_config.memory_mb or 1024)*1024*1024
        handle = lambda name: "/proc/self/fd/"+str(self.ns_handles[name])
        args=["taskset","-c",",".join(map(str,cpus)),"prlimit",f"--as={memory}:{memory}","--",
              "nsenter","--preserve-credentials","--user="+handle("user"),"--mount="+handle("mnt"),"--pid="+handle("pid"),
              "--ipc="+handle("ipc"),"--uts="+handle("uts"),"--net="+handle("net"),
              "--root="+handle("root"),"--wd="+handle("root"),"--","/usr/bin/busybox","env","-i",
              "PATH=/usr/local/bin:/usr/bin:/bin","HOME=/root","TMPDIR=/tmp","TERM=xterm-256color",
              "LANG=C.UTF-8","OPENBLAS_NUM_THREADS="+str(len(cpus)),"OMP_NUM_THREADS="+str(len(cpus))]
        args.extend(f"{k}={v}" for k,v in (self._merge_env(env) or {}).items())
        args.extend(["/bin/bash","-c","cd -- "+shlex.quote(cwd or self.workdir)+" && "+command])
        return args

    async def _call(self,command,*,cwd=None,env=None,stdin=None,timeout=None):
        p=await asyncio.create_subprocess_exec(*self._argv(command,cwd,env),
            pass_fds=tuple(self.ns_handles.values()),stdin=asyncio.subprocess.PIPE,stdout=asyncio.subprocess.PIPE,stderr=asyncio.subprocess.PIPE)
        try:
            out,err=await asyncio.wait_for(p.communicate(stdin),timeout)
        except BaseException:
            if p.returncode is None:
                p.kill()
                await p.wait()
            raise
        return p.returncode,out,err

    async def exec(self,command,cwd=None,env=None,timeout_sec=None,user=None):
        if user not in (None,0,"0","root"):
            raise ValueError("Diagnostic backend expects guest root inside a single-UID namespace")
        code,out,err=await self._call(command,cwd=cwd,env=env,timeout=timeout_sec)
        return ExecResult(return_code=code,stdout=out.decode(errors="replace"),stderr=err.decode(errors="replace"))

    async def upload_file(self,source_path,target_path):
        path=Path(target_path)
        cmd=f"mkdir -p -- {shlex.quote(str(path.parent))} && cat > {shlex.quote(str(path))}"
        code,_,err=await self._call(cmd,stdin=Path(source_path).read_bytes())
        if code: raise RuntimeError(err.decode(errors="replace"))

    async def download_file(self,source_path,target_path):
        q=shlex.quote(str(source_path))
        code,data,err=await self._call(f"test -f {q} && cat -- {q}")
        if code: raise FileNotFoundError(str(source_path))
        path=Path(target_path)
        path.parent.mkdir(parents=True,exist_ok=True)
        path.write_bytes(data)

    async def upload_dir(self,source_dir,target_dir):
        data=io.BytesIO()
        with tarfile.open(fileobj=data,mode="w") as tar:
            tar.add(source_dir,arcname=".")
        q=shlex.quote(str(target_dir))
        code,_,err=await self._call(f"mkdir -p -- {q} && tar --no-same-owner -xmf - -C {q}",stdin=data.getvalue())
        if code: raise RuntimeError(err.decode(errors="replace"))

    async def download_dir(self,source_dir,target_dir):
        q=shlex.quote(str(source_dir))
        code,data,err=await self._call(f"test -d {q} && tar -cf - -C {q} .")
        if code: raise FileNotFoundError(str(source_dir))
        # Never create links or special files from guest-generated artifacts.
        with tarfile.open(fileobj=io.BytesIO(data)) as tar:
            tar.extractall(target_dir,members=[x for x in tar if x.isfile() or x.isdir()],filter="data")
