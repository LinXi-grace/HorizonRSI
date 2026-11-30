"""Offline Harbor/Terminus integration test; no external model endpoint is used."""
import argparse
import json
import os
import threading
import time
import tarfile
from contextlib import contextmanager
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from unittest.mock import patch

from horizonrsi.domain_runtime import run_practice, run_target


@contextmanager
def mock_endpoint(command=None, *, duration=0.4, observed_policy=None):
    """Script the first terminal interaction, then accept the native finish prompt."""
    class Model(BaseHTTPRequestHandler):
        def log_message(self, *args):
            pass

        def do_POST(self):
            if self.path != "/v1/chat/completions":
                self.send_error(404)
                return
            payload = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
            self.server.calls += 1
            first = not any(m.get("role") == "assistant" for m in payload["messages"])
            if observed_policy is None:
                answer = {"analysis": "Check the available workspace.", "plan": "Run a local diagnostic.",
                          "commands": [{"keystrokes": command.rstrip() + "\n", "duration": duration}] if first else [],
                          "task_complete": not first}
            else:
                answer = observed_policy(payload["messages"])
            response = {"object": "chat.completion", "id": "local-domain-test", "model": payload["model"],
                        "system_fingerprint": "synthetic-domain-v1", "created": int(time.time()),
                        "choices": [{"index": 0, "finish_reason": "stop",
                                     "message": {"role": "assistant", "content": json.dumps(answer)}}],
                        "usage": {"prompt_tokens": 140, "completion_tokens": 30, "total_tokens": 170}}
            data = json.dumps(response).encode()
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)
    server = ThreadingHTTPServer(("127.0.0.1", 0), Model)
    server.calls = 0
    worker = threading.Thread(target=server.serve_forever, daemon=True)
    worker.start()
    try:
        with patch.dict(os.environ, {"HORIZONRSI_DOMAIN_FIXTURE_KEY": "local-fixture"}):
            yield {"model_id": "synthetic-domain-v1", "model_version": "synthetic-domain-v1",
                   "api_key_env": "HORIZONRSI_DOMAIN_FIXTURE_KEY", "context_tokens": 32000,
                   "provider_max_input_tokens": 32000, "max_output_tokens": 2048, "summarize_threshold": 8000,
                   "temperature": 0, "trial_cap_usd": 0.5, "input_usd_per_million": 1, "output_usd_per_million": 2,
                   "base_url": f"http://127.0.0.1:{server.server_port}/v1"}
    finally:
        server.shutdown()
        worker.join()
        server.server_close()


def main(out, checkout):
    resources = out / "resources"
    for part in ("data", "literature"):
        (resources / part).mkdir(parents=True)
    (resources / "literature/method.txt").write_text("A sampling study.\n")
    (resources / "data/observations.csv").write_text("1\n2\n3\n")
    for reading in (False, True):
        stage = out / ("reading" if reading else "research")
        method = "test ! -e /app/data && echo literature-only" if reading else (
            "python3 -c \"import numpy as n; print(n.loadtxt('/app/data/observations.csv').mean())\"")
        cmd = ("test ! -e /tests/test.sh && test ! -e /solution/solve.sh && "
               "test -f /app/literature/method.txt && touch /app/prior-only && " + method + " > /app/handoff/check.txt")
        with mock_endpoint(cmd) as model:
            r = run_practice(folder=stage, resources=resources, scope="Study repeated observations.",
                             reading_only=reading, seconds=90, model=model)
        assert (stage / "handoff/check.txt").read_text().strip() == ("literature-only" if reading else "2.0")
        assert r["successful_api_calls"] == 3 and r["provider_http_status_counts"] == {"200": 3}
        assert r["last_provider_http_status"] == 200 and r["unsettled_calls"] == 0
        assert r["score"] is None and r["api_calls"] == 3 and r["cost_usd"] == 0 and r["tool_calls"] >= 1
        print(stage.name, r["termination"], r["exported"], flush=True)
    for target in ("iod-mode-separation", "variable-star-vetting"):
        cmd = ("test ! -e /tests/test.sh && test ! -e /solution/solve.sh && "
               "test ! -e /app/prior-only && test ! -e /app/literature && "
               "mkdir -p /logs/artifacts/research-notes && "
               "cat /app/handoff/check.txt > /logs/artifacts/research-notes/import-proof.txt")
        with mock_endpoint(cmd) as model:
            r = run_target(folder=out / target, checkout=checkout, task_id=target, handoff=out / "research/handoff",
                           seconds=90, model=model)
        assert r["score"] == 0 and r["api_calls"] == 3 and r["cost_usd"] == 0 and r["tool_calls"] >= 1
        assert r["received_handoff"].keys() == {"check.txt"}
        with tarfile.open(out / target / "workspace.tgz") as archive:
            assert archive.extractfile("logs/artifacts/research-notes/import-proof.txt").read() == b"2.0\n"
        print(target, r["termination"], r["score"], flush=True)


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--output", type=Path, required=True)
    p.add_argument("--checkout", type=Path, default=Path(".upstream/terminal-bench-science"))
    a = p.parse_args()
    main(a.output, a.checkout)
