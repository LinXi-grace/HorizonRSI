"""Extend the verified study fixtures with MRI and variable-star public payloads."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import tempfile

from prepare_bwrap_fixture import clone, command, copy, install_wheels, shared_objects, wheels


def locked(directory, lockfile):
    wanted=[]
    for raw in lockfile.read_text().splitlines():
        row=raw.split("#")[0].strip()
        if row:
            name,version=row.split("==")
            wanted+=wheels(directory,[name.replace("-","_").lower()+"-"+version])
    return wanted


def build(a):
    project=a.project.resolve()
    tasks=project/".upstream/terminal-bench-science/tasks"
    for name,relative in [("mri-harmonization","life-sciences/neuroscience"),("variable-star-vetting","physical-sciences/astronomy")]:
        destination=a.roots/name
        if destination.exists():
            if (destination/"build.json").is_file():continue
            raise FileExistsError(destination)
        task=tasks/relative/name
        science=project.parent/"HorizonRSI_phase1_screen"
        tools=project/".runtime/fixture-wheels"
        deps_by_role={}
        with tempfile.TemporaryDirectory(dir=a.roots.parent) as tmp:
            staging=Path(tmp)/name
            staging.mkdir()
            for role in ("agent","verifier"):
                root=staging/role
                clone(a.roots/"terminus-smoke"/role,root)
                if name=="mri-harmonization":
                    datasets="app";deps=wheels(science,["numpy-1.26.4"])
                    if role=="verifier":
                        deps+=wheels(tools,["pytest-8.4.1","pytest_json_ctrf-0.3.5","iniconfig","packaging","pluggy","pygments"])
                    (root/"app/submission").mkdir(exist_ok=True)
                    if role=="agent":
                        for file in ("metrics.py","evaluate.py"):
                            copy(task/"environment"/file,root/"app"/file)
                else:
                    datasets="root";upstream="environment" if role=="agent" else "tests"
                    deps=locked(project/f".runtime/star-wheels-{upstream}",task/upstream/"requirements.lock")
                    (root/"root/results").mkdir(exist_ok=True)
                    if role=="agent" and a.node and a.node.is_file():
                        copy(a.node,root/"usr/bin/node")
                        for lib in shared_objects(a.node):copy(lib,root/str(lib).lstrip("/"))
                    if role=="agent":
                        command(root/"etc/profile",'export PYTHONHASHSEED=0 OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1')
                        for exe in ("curl","rg"):
                            if src:=shutil.which(exe):
                                copy(src,root/"usr/bin"/exe)
                                for lib in shared_objects(src):copy(lib,root/str(lib).lstrip("/"))
                        ca=Path("/etc/ssl/certs/ca-certificates.crt")
                        if ca.is_file():copy(ca,root/"etc/ssl/certs/ca-certificates.crt")
                if role=="agent":
                    shutil.copytree(task/"environment/data",root/datasets/"data",dirs_exist_ok=True)
                else:
                    shutil.copytree(task/"tests",root/"tests",dirs_exist_ok=True)
                    command(root/"usr/bin/pytest","#!/usr/bin/python3\nimport pytest\nraise SystemExit(pytest.console_main())")
                install_wheels(deps,root/"opt/python/lib/python3.12/site-packages")
                deps_by_role[role]={p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in deps}
            (staging/"build.json").write_text(json.dumps({"task":name,"python":"3.12.16","architecture":os.uname().machine,"wheels":deps_by_role,"base":"terminus-smoke","node":str(a.node) if name=="variable-star-vetting" and a.node else None},indent=2)+"\n")
            staging.rename(destination)
        print(destination,flush=True)


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("--project",type=Path,required=True)
    parser.add_argument("--roots",type=Path,required=True)
    parser.add_argument("--node",type=Path)
    build(parser.parse_args())
