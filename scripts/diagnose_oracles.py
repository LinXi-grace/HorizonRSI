"""CPU-only Linux diagnostic of six pinned task implementations using bubblewrap.
Does not produce Harbor-native scores. Requires GNU time, taskset, prlimit and
configured read-only Python 3.12 prefix/site-packages; see docs/task_screening.md.
"""
import argparse
import hashlib
import json
import os
import shutil
import subprocess
import time
import tomllib
from pathlib import Path

# Declared upstream Docker WORKDIR, checked against each recipe.
CWD = {
    "eeg-erp-recovery": "/app", "mri-harmonization": "/app/submission",
    "clinical-metadata-recovery": "/root", "variable-star-vetting": "/root",
    "iod-mode-separation": "/app", "sparse-network-assimilation": "/app", "internal-tide-flux": "/app",
}


def run(args, mode, repeat):
    target = Path(args.task_dir).resolve()
    task = target.name
    config = tomllib.loads((target/"task.toml").read_text())
    if task not in CWD:
        raise ValueError("Only the reviewed recipes have an equivalent diagnostic layout")
    stage = Path(args.out).resolve()/f"{task}-{mode}-{repeat}"
    stage.mkdir(parents=True,exist_ok=False)
    start = time.monotonic()
    env = config["environment"]
    report = dict(task=task, mode=mode, repeat=repeat, backend="non-Harbor bubblewrap",
                  model=None, build_seconds=None, cpus=env["cpus"], ram_mb=env["memory_mb"],
                  memory_enforcement="per-process virtual address limit, not container-wide RSS",
                  environment_image=None, declared_network=env.get("network_mode"), actual_network="isolated",
                  cpu_model=next((l.split(":",1)[-1].strip() for l in Path("/proc/cpuinfo").read_text().splitlines() if l.startswith("model name")),None))
    for scope in ["run","verify"]:
        for d in ["app/submission","app/results","root/results","logs/verifier"]:
            (stage/scope/d).mkdir(parents=True,exist_ok=True)
    (stage/"bin").mkdir()
    for cmd in ["python","python3"]:
        (stage/"bin"/cmd).symlink_to("/opt/python/bin/python3.12")
    (stage/"bin/pytest").write_text("#!/bin/sh\nexec /opt/python/bin/python3.12 -m pytest \"$@\"\n")
    (stage/"bin/pytest").chmod(0o755)
    def launch(scope, name, command):
        work = stage/scope
        prefix = ["bwrap","--die-with-parent","--unshare-all","--new-session",
                  "--ro-bind","/usr","/usr","--symlink","usr/lib","/lib","--symlink","usr/lib64","/lib64",
                  "--symlink","usr/bin","/bin","--proc","/proc","--dev","/dev","--tmpfs","/tmp",
                  "--ro-bind",args.python_prefix,"/opt/python","--ro-bind",args.site_packages,"/opt/site",
                  "--ro-bind",args.plugins,"/opt/plugins","--ro-bind",str(stage/"bin"),"/opt/bin",
                  "--setenv","PATH","/opt/bin:/opt/python/bin:/usr/bin:/bin",
                  "--setenv","PYTHONPATH","/opt/plugins:/opt/site","--setenv","HOME","/root",
                  "--setenv","LC_ALL","C.UTF-8","--setenv","OPENBLAS_NUM_THREADS",str(env["cpus"]),
                  "--setenv","OMP_NUM_THREADS",str(env["cpus"]),"--setenv","PYTHONDONTWRITEBYTECODE","1"]
        if task=="internal-tide-flux":
            # The verifier deliberately clears PYTHONPATH for its scientific subprocess.
            prefix += ["--ro-bind",args.plugins,"/opt/python/lib/python3.12/site-packages"]
        for path in ["app","root","logs"]:
            prefix += ["--bind",str(work/path),"/"+path]
        if scope=="run":
            base=CWD[task].split("/")[1]
            prefix += ["--ro-bind",str(target/"environment/data"),f"/{base}/data"]
            if mode=="oracle":
                prefix += ["--ro-bind",str(target/"solution"),"/solution"]
            if task=="mri-harmonization":
                for fn in ["metrics.py","evaluate.py"]:
                    prefix+=["--ro-bind",str(target/"environment"/fn),"/app/"+fn]
        else:
            prefix+=["--ro-bind",str(target/"tests"),"/tests"]
        cpus=",".join(map(str,sorted(os.sched_getaffinity(0))[:env["cpus"]]))
        limit=env["memory_mb"]*1024*1024
        cmd=["timeout","-k","3",str(args.limit),"taskset","-c",cpus,"prlimit",f"--as={limit}",
             "--",*prefix,"--chdir",CWD[task] if scope=="run" else "/","--","/usr/bin/time","-f","%M","-o","/logs/peak-kib",*command]
        before=time.monotonic()
        with (stage/(name+".log")).open("wb") as log:
            proc=subprocess.run(cmd,stdout=log,stderr=subprocess.STDOUT,env={"PATH":"/usr/bin:/bin","HOME":"/nonexistent"})
        usage_file=work/"logs/peak-kib"
        usage=usage_file.read_text().splitlines() if usage_file.exists() else []
        return dict(wall_s=round(time.monotonic()-before,3),exit_code=proc.returncode,
                    max_rss_kib=int(usage[-1]) if usage and usage[-1].isdigit() else None)
    report["setup_s"]=round(time.monotonic()-start,3)
    report["oracle"]=launch("run","execution",["bash","/solution/solve.sh"] if mode=="oracle" else ["true"])
    transferred=[]
    for artifact in config["artifacts"]:
        source=stage/"run"/artifact.lstrip("/")
        if source.is_file():
            dest=stage/"verify"/artifact.lstrip("/")
            dest.parent.mkdir(parents=True,exist_ok=True); shutil.copyfile(source,dest)
            transferred.append({"path":artifact,"bytes":dest.stat().st_size,"sha256":hashlib.sha256(dest.read_bytes()).hexdigest()})
    report["artifacts"]=transferred
    report["verifier"]=launch("verify","verifier",["bash","/tests/test.sh"])
    reward=stage/"verify/logs/verifier/reward.txt"
    report["diagnostic_reward"]=float(reward.read_text()) if reward.exists() else None
    report["native_harbor_reward"]=None
    report["total_s"]=round(time.monotonic()-start,3)
    (stage/"receipt.json").write_text(json.dumps(report,indent=2)+"\n")
    print(json.dumps({k:report[k] for k in ["task","mode","repeat","oracle","verifier","diagnostic_reward"]}),flush=True)


if __name__=="__main__":
    p=argparse.ArgumentParser()
    for arg in ["task-dir","out","python-prefix","site-packages","plugins"]:
        p.add_argument("--"+arg,required=True)
    p.add_argument("--mode",choices=["oracle","nop"],default="oracle")
    p.add_argument("--repeat",type=int,default=1)
    p.add_argument("--limit",type=int,default=900)
    a=p.parse_args(); run(a,a.mode,a.repeat)
