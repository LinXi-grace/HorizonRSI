"""Prepare Linux x86_64 study-only guest roots from selected wheels and system tools.

Run on the execution host; the target must support hardlinks, symlinks and POSIX modes.
Two preconfigured tasks only. These are fixed-package substitutes for OCI images.
"""
import argparse
import hashlib
import json
import os
import re
import shutil
import subprocess
import tempfile
import zipfile
from pathlib import Path

TOOLS = ("bash","busybox","tmux","tar","env","timeout","date","stty","infocmp","tput",
         "grep","sed","awk","sort","find","xargs","head","tail","cat","wc","ls","file",
         "du","df","chmod","chown","id","seq","mkdir","mktemp","readlink","dirname","sleep",
         "setsid","tee","tr","dd","mv","cp","rm","ln","touch","printf","sha256sum","base64",
         "ps","tty","uname","kill","clear","ldd","gzip","unzip")
PATHS = ("proc","dev","tmp","root","run","app","tests","solution","logs","artifacts",
         "usr/bin","usr/local/bin","etc","var/tmp","var/run","opt")
def copy(src,dst):
    dst.parent.mkdir(parents=True,exist_ok=True)
    if not dst.exists(): shutil.copy2(src,dst)

def command(path, script):
    path.write_text(script+'\n')
    path.chmod(0o755)

def clone(src,dst):
    shutil.copytree(src,dst,symlinks=True,copy_function=os.link)

def shared_objects(src):
    lines=subprocess.run(["ldd",str(src)],text=True,capture_output=True).stdout.splitlines()
    for line in lines:
        match=re.search(r"(?:=>\s+)?(/[^\s]+)\s+\(",line)
        if match: yield Path(match.group(1))

def wheels(folder, names):
    chosen=[]
    for spec in names:
        matches=sorted(folder.glob(spec+"-*.whl"))
        if len(matches)!=1: raise ValueError(f"Expected one wheel for {spec}, found {matches}")
        chosen.extend(matches)
    return chosen

def install_wheels(paths,site):
    for path in paths:
        with zipfile.ZipFile(path) as z:
            for member in z.infolist():
                bits=Path(member.filename)
                if bits.is_absolute() or ".." in bits.parts: raise ValueError(member.filename)
            z.extractall(site)

def build(a,stage):
    base=stage/"base"
    for path in PATHS:(base/path).mkdir(parents=True,exist_ok=True)
    (base/"tmp").chmod(0o1777);(base/"var/tmp").chmod(0o1777)
    (base/"bin").symlink_to("usr/bin")
    (base/"etc/passwd").write_text("root:x:0:0:Guest:/root:/bin/bash\nnobody:x:65534:65534:Unprivileged:/nonexistent:/bin/sh\n")
    (base/"etc/group").write_text("root:x:0:\nnogroup:x:65534:\n")
    (base/"etc/nsswitch.conf").write_text("passwd: files\ngroup: files\nhosts: files dns\n")
    (base/"etc/hosts").write_text("127.0.0.1 localhost\n::1 localhost\n")
    (base/"etc/os-release").write_text('ID=ubuntu\nNAME="HorizonRSI guest (Ubuntu host libraries)"\n')
    for cmd in TOOLS:
        src=shutil.which(cmd)
        if not src: continue
        dst=base/"usr/bin"/cmd
        copy(src,dst)
        for dep in shared_objects(src): copy(dep,base/str(dep).lstrip("/"))
    (base/"usr/bin/sh").symlink_to("bash")
    for name in subprocess.check_output(["busybox","--list"],text=True).splitlines():
        dest=base/"usr/bin"/name
        if "/" not in name and not dest.exists():dest.symlink_to("busybox")
    for path in [Path("/lib/terminfo"),Path("/usr/share/terminfo")]:
        if path.is_dir():shutil.copytree(path,base/str(path).lstrip("/"),dirs_exist_ok=True)
    shutil.copytree(Path("/usr/lib/locale/C.UTF-8"),base/"usr/lib/locale/C.UTF-8",dirs_exist_ok=True)
    # Copy only a freshly distributed interpreter and its standard library, never site customization.
    py="python3.12"
    binpath=base/"opt/python/bin";binpath.mkdir(parents=True)
    copy(a.python_prefix/"bin"/py,binpath/py)
    lib=base/"opt/python/lib";lib.mkdir()
    for path in (a.python_prefix/"lib").glob("libpython*.so*"):copy(path,lib/path.name)
    shutil.copytree(a.python_prefix/"lib"/py,lib/py,ignore=shutil.ignore_patterns("site-packages","__pycache__","test","tests","ensurepip"))
    site=lib/py/"site-packages";site.mkdir()
    for src in [a.python_prefix/"bin"/py,*(a.python_prefix/"lib"/py/"lib-dynload").glob("*.so")]:
        for dep in shared_objects(src):
            if a.python_prefix in dep.parents: continue
            copy(dep,base/str(dep).lstrip("/"))
    for name in ["python","python3","python3.12"]:
        dest=base/"usr/bin"/name
        if dest.is_symlink(): dest.unlink()
        dest.symlink_to("/opt/python/bin/python3.12")
    for dep in ["libz.so.1","libstdc++.so.6","libgcc_s.so.1","libgomp.so.1","libnss_files.so.2","libnss_dns.so.2"]:
        found=next((p for dir in ["/lib/x86_64-linux-gnu","/usr/lib/x86_64-linux-gnu"] if (p:=Path(dir)/dep).exists()),None)
        if found:copy(found,base/"lib/x86_64-linux-gnu"/dep)
    install_wheels(wheels(a.tools,["asciinema-2.4.0"]),site)
    command(base/"usr/bin/asciinema",'#!/usr/bin/python3\nfrom asciinema.__main__ import main\nimport sys\nsys.exit(main())')
    for task in ("terminus-smoke","iod-mode-separation"):
        for role in ("agent","verifier"):
            r=stage/task/role;r.parent.mkdir(exist_ok=True);clone(base,r)
            if task=="terminus-smoke": continue
            target=r/"opt/python/lib"/py/"site-packages"
            numeric=wheels(a.numeric,["numpy-2.1.3"]+(["scipy-1.14.1"] if role=="agent" else []))
            install_wheels(numeric,target)
            if role=="agent":
                shutil.copytree(a.iod/"environment/data",r/"app/data")
            else:
                test_deps=wheels(a.tools,["pytest-8.4.1","pytest_json_ctrf-0.3.5","iniconfig","packaging","pluggy","pygments"])
                install_wheels(test_deps,target);shutil.copytree(a.iod/"tests",r/"tests",dirs_exist_ok=True)
                command(r/"usr/bin/pytest","#!/usr/bin/python3\nimport pytest\nraise SystemExit(pytest.console_main())")
            (r/"app/results").mkdir(exist_ok=True)
    shutil.rmtree(base)
    return sorted(set(wheels(a.tools,["asciinema-2.4.0","pytest-8.4.1","pytest_json_ctrf-0.3.5","iniconfig","packaging","pluggy","pygments"])+wheels(a.numeric,["numpy-2.1.3","scipy-1.14.1"])))

def main():
    p=argparse.ArgumentParser()
    for name in ("roots","tools","numeric","python-prefix","iod"):
        p.add_argument("--"+name,type=Path,required=True)
    a=p.parse_args();a.roots.parent.mkdir(parents=True,exist_ok=True)
    if a.roots.exists():raise FileExistsError(a.roots)
    with tempfile.TemporaryDirectory(dir=a.roots.parent) as scratch:
        stage=Path(scratch)/"roots"; stage.mkdir(); used=build(a,stage)
        (stage/"build.json").write_text(json.dumps({"host":os.uname().nodename,"kernel":os.uname().release,
        "interpreter":str(a.python_prefix),"iod_input":str(a.iod),"wheels":{f.name:hashlib.sha256(f.read_bytes()).hexdigest() for f in used},
        "source":"Selected Ubuntu host programs and shared libraries, uv CPython 3.12.16, pinned scientific wheels; not original Debian OCI filesystem."},indent=2)+"\n")
        stage.rename(a.roots)
    print(a.roots)

if __name__=="__main__": main()
