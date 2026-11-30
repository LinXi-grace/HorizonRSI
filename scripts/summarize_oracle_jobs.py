"""Publish scalar phase durations and trial hashes without distributing task solutions."""
import argparse
import hashlib
import json
from datetime import datetime
from pathlib import Path


def duration(phase):
    if phase and phase.get("started_at") and phase.get("finished_at"):
        return (datetime.fromisoformat(phase["finished_at"]) - datetime.fromisoformat(phase["started_at"])).total_seconds()
    return None


def main():
    p=argparse.ArgumentParser();p.add_argument("jobs",type=Path);p.add_argument("out",type=Path)
    args=p.parse_args(); rows=[]
    for path in sorted(args.jobs.glob("*/*/result.json")):
        result=json.loads(path.read_text())
        error=result.get("exception_info") or {}
        message=error.get("exception_message","")
        if "Building h5py requires pkg-config" in message:
            message="linux/arm64 h5py 3.11.0 source build missing pkg-config/HDF5 headers"
        rows.append(dict(job=path.parent.parent.name, task=result.get("task_name"), trial=result.get("trial_name"),
            agent=(result.get("agent_info") or {}).get("name"), rcpt_sha256=hashlib.sha256(path.read_bytes()).hexdigest(),
            started=result.get("started_at"),wall_s=duration(result),
            image_build_s=None,environment_setup_s=duration(result.get("environment_setup")),
            agent_setup_s=duration(result.get("agent_setup")),execution_s=duration(result.get("agent_execution")),
            verifier_s=duration(result.get("verifier")),reward_valid=result.get("reward_valid"),
            reward=((result.get("verifier_result") or {}).get("rewards") or {}).get("reward"),
            failure_type=error.get("exception_type"), failure=message[-350:] or None))
    args.out.write_text(json.dumps(rows,indent=2)+"\n")


if __name__=="__main__":
    main()
