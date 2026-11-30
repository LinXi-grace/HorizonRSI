"""Real Harbor/Docker transport smoke; runs only a fabricated, offline arithmetic task."""
import argparse
import asyncio
import json
import tempfile
import uuid
from pathlib import Path

from harbor.agents.nop import NopAgent
from horizonrsi.__main__ import initial
from horizonrsi.adapter import prepare
from horizonrsi.trial import dump, execute

IMAGE = "aisiuk/inspect-tool-support@sha256:fb045da8203aea656785c758f7147b003cfe21f213e9048a38be0a33242a5b3d"


class SmokeResearcher(NopAgent):
    async def run(self, instruction, environment, context):
        assert "Your research deadline is Unix timestamp" in instruction
        reply = await environment.exec("test ! -e /tests/test.sh && test ! -e /solution/solve.sh && "
              "test ! -e /app/value && mkdir -p /app /logs/artifacts/research-notes && "
              "echo checked > /logs/artifacts/research-notes/protocol.txt && echo 7 > /app/value")
        assert reply.return_code == 0, str(reply)
        if "timeout-smoke" in instruction:
            # This process is detached from the agent coroutine. The verifier
            # should still see 7 after the deadline, not its delayed sentinel.
            reply = await environment.exec("nohup sh -c 'sleep 3; echo 0 > /app/value' </dev/null >/dev/null 2>&1 &")
            assert reply.return_code == 0
            await asyncio.sleep(20)


async def main(out,backend):
    out.mkdir(parents=True, exist_ok=True)
    summary = []
    for mode in ("nop","oracle","timeout-smoke","early-smoke"):
        uid = uuid.uuid4().hex
        work = out/uid
        work.mkdir()
        source = work/"fixture"
        for subdir in ("environment","solution","tests"):
            (source/subdir).mkdir(parents=True)
        (source/"instruction.md").write_text(mode+"\nYou have 28800 seconds to complete this task.\n")
        for phase in (("environment",) if backend=="harbor" else ()):
            (source/phase/"docker-compose.yaml").write_text(
                "services:\n  main:\n    image: "+IMAGE+"\n    pull_policy: never\n    network_mode: none\n")
        (source/"task.toml").write_text(f"""schema_version="1.4"
artifacts=["/app/value"]
[task]
name="horizonrsi/arithmetic-smoke"
[agent]
timeout_sec=28800
[environment]
docker_image="{IMAGE}"
network_mode="public"
cpus=1
memory_mb=384
[verifier]
environment_mode="separate"
timeout_sec=30
[verifier.environment]
network_mode="public"
cpus=1
memory_mb=384
""")
        (source/"solution/solve.sh").write_text("#!/bin/sh\nmkdir -p /app && echo 7 > /app/value\n")
        (source/"tests/test.sh").write_text("#!/bin/sh\nmkdir -p /logs/verifier\nif grep -qx 7 /app/value; then echo 1; else echo 0; fi > /logs/verifier/reward.txt\n")
        dest=work/"task"
        budget=2 if mode=="timeout-smoke" else 12
        cfg=prepare(source,dest,budget,"native",static_network=backend=="bwrap-diagnostic")
        # Offline smoke uses docker's static network_mode:none in BOTH Compose
        # files; no internet/egress-proxy image needed on an offline workstation.
        cfg_path=dest/"task.toml"
        if backend=='harbor': cfg_path.write_text(cfg_path.read_text().replace('network_mode = "no-network"','network_mode = "public"'))
        ag=mode if mode in ("oracle","nop") else "smoke"
        r=initial("arithmetic-smoke","synthetic",cfg,ag,budget,"native",1,uid,{},"synthetic")
        if ag == "smoke": r["run_kind"]="smoke"
        await execute(work,dest,r,{},None, smoke_agent_path="tests.docker_smoke:SmokeResearcher" if ag=="smoke" else None,backend=backend,boundary_probe_seconds=2 if mode=="timeout-smoke" else 0)
        dump(work/"record.json",r)
        summary.append({k:r.get(k) for k in ("run_id","agent","budget_seconds","actual_seconds","termination","score","exception_type","deliverable_status","timing")}|{"case":mode})
        dump(out/"summary.json",summary)
        print(mode,r["termination"],r["score"],flush=True)
        assert r["score"] == (0.0 if mode=="nop" else 1.0), r
        assert r["termination"] == ("timeout" if mode=="timeout-smoke" else "normal")
    return summary


if __name__ == "__main__":
    p=argparse.ArgumentParser(); p.add_argument("--output",type=Path,default=Path("runs/docker-smoke"))
    p.add_argument("--backend",choices=("harbor","bwrap-diagnostic"),default="harbor")
    args=p.parse_args(); asyncio.run(main(args.output.resolve(),args.backend))
