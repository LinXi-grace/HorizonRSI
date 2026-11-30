"""Drive the unmodified Harbor Terminus-2 agent with a deterministic loopback chat server."""
import argparse
import asyncio
import json
import os
import threading
import time
import uuid
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
from pathlib import Path
from unittest.mock import patch

from horizonrsi.__main__ import initial, finish_usage
from horizonrsi.adapter import prepare
from horizonrsi.budget import Relay
from horizonrsi.trial import dump,execute
from tests.docker_smoke import IMAGE


def main(output,tools_dir,pilot_task=None,backend="offline-docker"):
    uid=uuid.uuid4().hex
    out=output.resolve()/uid
    source=out/"fixture"
    for name in ("environment","tests"):
        (source/name).mkdir(parents=True)
    (source/"instruction.md").write_text("Save the sum 2 + 5 in /app/value. You have 28800 seconds to complete this task.")
    (source/"task.toml").write_text(f"""schema_version="1.4"
artifacts=["/app/value"]
[task]
name="horizonrsi/terminus-smoke"
[agent]
timeout_sec=28800
[environment]
docker_image="{IMAGE}"
cpus=1
memory_mb=384
[verifier]
environment_mode="separate"
timeout_sec=45
""")
    (source/"tests/test.sh").write_text("#!/bin/sh\nmkdir -p /logs/verifier\nif grep -qx 7 /app/value; then echo 1; else echo 0; fi > /logs/verifier/reward.txt\n")
    class LocalModel(BaseHTTPRequestHandler):
        def log_message(self,*args): pass
        def do_POST(self):
            data=json.loads(self.rfile.read(int(self.headers["Content-Length"])))
            assert self.path=="/v1/chat/completions"
            self.server.calls += 1
            answer={"analysis":"Inspect the terminal.","plan":"Save the sum.","commands":[],"task_complete":True}
            if self.server.calls==1:
                answer.update(task_complete=False,
                    commands=[{"keystrokes":"mkdir -p /app && echo $((2+5)) > /app/value && cat /app/value\n","duration":0.2}])
            if pilot_task and self.server.calls==1:
                answer["commands"]=[{"keystrokes":"mkdir -p /logs/artifacts/research-notes && ls /app/data > /logs/artifacts/research-notes/input-check.txt && cat /logs/artifacts/research-notes/input-check.txt\n","duration":0.2}]
            obj={"object":"chat.completion","id":"chatcmpl-fixture","model":data["model"], "system_fingerprint":"fixture-fp-v1","created":int(time.time()),
                 "choices":[{"index":0,"finish_reason":"stop","message":{"role":"assistant","content":json.dumps(answer)}}],
                 "usage":{"prompt_tokens":140,"completion_tokens":30,"total_tokens":170,"prompt_tokens_details":{"cached_tokens":20}}}
            body=json.dumps(obj).encode()
            self.send_response(200); self.send_header("Content-Type","application/json"); self.send_header("Content-Length",str(len(body)))
            self.end_headers(); self.wfile.write(body)
    server=ThreadingHTTPServer(("127.0.0.1",0),LocalModel)
    server.calls=0
    th=threading.Thread(target=server.serve_forever); th.start()
    try:
        conf=dict(model_id="synthetic-horizon-v1",model_version="synthetic-v1",api_key_env="HORIZONRSI_MOCK_KEY",
            context_tokens=32000,provider_max_input_tokens=32000,max_output_tokens=2048,summarize_threshold=8000,temperature=0,trial_cap_usd=.5,
            input_usd_per_million=1,output_usd_per_million=2,base_url=f"http://127.0.0.1:{server.server_port}/v1")
        if pilot_task:
            from horizonrsi.__main__ import run
            cfgpath=out/"fake-model.json"
            dump(cfgpath,conf)
            pilotout=out/"pilot"
            args=argparse.Namespace(agent="terminus-2",repeat=1,task=pilot_task,authorize_paid=True,model_config=cfgpath,
                tools_dir=tools_dir,checkout=Path(".upstream/terminal-bench-science"),output=pilotout,hours=2,
                condition="native",backend=backend)
            with patch.dict(os.environ,{"HORIZONRSI_MOCK_KEY":"fake-local-credential"}):
                run(args)
            paths=list(pilotout.glob("*/record.json"))
            if not paths:
                private=Path(os.environ.get("HORIZONRSI_PRIVATE_RUNS",str(Path.home()/".local/state/horizonrsi/runs")))
                paths=[p for p in private.glob("*/record.json") if json.loads(p.read_text()).get("model_id")==conf["model_id"]]
            recpath=max(paths,key=lambda p:p.stat().st_mtime_ns)
            r=json.loads(recpath.read_text())
            r.update(run_kind="smoke",test_api_fee_usd=0)
            dump(recpath,r); print(recpath,r["score"],r["termination"],server.calls,flush=True)
            assert r["score"]==0 and r["api_calls"]==server.calls==3 and r["tool_calls"]>=1
            return
        cfg=prepare(source,out/"task",65,"native",static_network=True)
        r=initial("terminus-smoke","synthetic",cfg,"terminus-2",65,"native",1,uid,conf,"synthetic")
        r["run_kind"]="smoke"
        with patch.dict(os.environ,{"HORIZONRSI_MOCK_KEY":"fake-local-credential"}), Relay(conf) as relay:
            asyncio.run(execute(out,out/"task",r,conf,relay,backend=backend,tools_dir=tools_dir))
            finish_usage(r,relay,out)
        r["test_api_fee_usd"]=0
        dump(out/"record.json",r); print(out/"record.json",r["score"],r["termination"],server.calls,flush=True)
        assert r["score"]==1 and r["api_calls"]==server.calls and r["tool_calls"]>=1
        assert r["input_tokens"]==140*server.calls
    finally:
        server.shutdown();server.server_close();th.join()


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("--output",type=Path,default=Path("runs/terminus-smoke"))
    p.add_argument("--tools-dir",type=Path)
    p.add_argument("--backend",choices=("offline-docker","bwrap-diagnostic"),default="offline-docker")
    p.add_argument("--pilot-task", choices=("iod-mode-separation",))
    args=p.parse_args();main(args.output,args.tools_dir.resolve() if args.tools_dir else None,args.pilot_task,args.backend)
