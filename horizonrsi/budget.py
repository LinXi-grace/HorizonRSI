"""Per-trial host-side OpenAI chat relay. Never stores prompts, replies or secrets."""
import json
import os
import secrets
import threading
import time
import urllib.error
import urllib.request
from decimal import Decimal
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlsplit


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


class Ledger:
    """Reserve a maximum context and completion before each upstream attempt."""
    def __init__(self, conf):
        self.cap = Decimal(str(conf["trial_cap_usd"]))
        self.input_price = Decimal(str(conf["input_usd_per_million"]))
        self.output_price = Decimal(str(conf["output_usd_per_million"]))
        self.max_input = int(conf["provider_max_input_tokens"])
        if self.max_input < int(conf["context_tokens"]):
            raise ValueError("Provider hard input limit must cover the experimental context limit")
        self.provider_bound_violation = False
        self.max_output = int(conf["max_output_tokens"])
        if not all(v.is_finite() and v > 0 for v in (self.cap, self.input_price, self.output_price)):
            raise ValueError("Require positive, finite spending cap and upper-bound token prices")
        if not 0 < self.max_output < self.max_input:
            raise ValueError("Invalid model context/output limits")
        self.reserve = self.price(self.max_input, self.max_output)
        self.used = Decimal(0)
        self.denied = False
        self.pending = 0
        self.entries = []
        self.lock = threading.Lock()

    def price(self, inputs, outputs):
        return (inputs * self.input_price + outputs * self.output_price) / 1_000_000

    def acquire(self):
        with self.lock:
            if self.provider_bound_violation or self.used + self.reserve > self.cap:
                self.denied = True
                return False
            self.used += self.reserve
            self.pending += 1
            return True

    def settle(self, usage, started, status, provider_model, fingerprint=None):
        with self.lock:
            record = dict(started_at_unix=started, finished_at_unix=time.time(),
                          status=status, provider_model=provider_model, system_fingerprint=fingerprint, usage=usage)
            self.entries.append(record)
            self.pending -= 1
            if not usage:
                return
            inputs = usage.get("prompt_tokens")
            outputs = usage.get("completion_tokens")
            if not all(isinstance(n, int) and n >= 0 for n in (inputs, outputs)):
                return
            if inputs > self.max_input or outputs > self.max_output:
                self.provider_bound_violation = True
            observed = self.price(inputs, outputs)
            self.used += observed - self.reserve


class Relay:
    def __init__(self, conf):
        self.conf = conf
        self.ledger = Ledger(conf)
        upstream = urlsplit(conf["base_url"])
        if not ((upstream.scheme == "https" or
                (upstream.scheme == "http" and upstream.hostname in ("localhost", "127.0.0.1")))
                and upstream.hostname and not upstream.username and not upstream.password
                and not upstream.fragment and not upstream.query):
            raise ValueError("Use an HTTPS inference endpoint or a loopback mock")
        key = os.environ[conf["api_key_env"]]
        self.token = secrets.token_hex(32)
        # No redirects or retries; every potentially billable attempt must be counted.
        client = urllib.request.build_opener(NoRedirect())
        url = conf["base_url"].rstrip("/") + "/chat/completions"
        ledger = self.ledger
        token = self.token

        class Handler(BaseHTTPRequestHandler):
            def log_message(self, *args):
                pass

            def respond(self, status, body):
                self.send_response(status)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)

            def do_POST(self):
                if self.path != "/v1/chat/completions" or self.headers.get("Authorization") != "Bearer "+token:
                    self.respond(403, b'{"error":"Invalid relay request"}')
                    return
                length = int(self.headers.get("Content-Length", 0))
                if not 0 < length < 48_000_000:
                    self.respond(400, b'{"error":"Invalid payload length"}')
                    return
                payload = json.loads(self.rfile.read(length))
                if payload.get("stream") or payload.get("n", 1) != 1 or payload["model"] != conf["model_id"]:
                    self.respond(400, b'{"error":"Invalid model, stream or n"}')
                    return
                field = "max_completion_tokens" if "max_completion_tokens" in payload else "max_tokens"
                payload[field] = min(ledger.max_output, int(payload.get(field) or ledger.max_output))
                if not ledger.acquire():
                    self.respond(403, b'{"error":{"message":"HorizonRSI trial cost limit","type":"permission_error"}}')
                    return
                req = urllib.request.Request(url, json.dumps(payload).encode(),
                    {"Content-Type":"application/json","Authorization":"Bearer "+key})
                start = time.time()
                status, usage, model, fingerprint = 502, None, None, None
                body = b'{"error":"Upstream connection or payload failed"}'
                try:
                    with client.open(req, timeout=conf.get("request_timeout_seconds", 300)) as res:
                        body = res.read()
                        obj = json.loads(body)
                        status, usage, model = res.status, obj.get("usage"), obj.get("model")
                        fingerprint = obj.get("system_fingerprint")
                except urllib.error.HTTPError as exc:
                    status = exc.code
                    body = json.dumps({"error":{"message":f"Upstream HTTP {status}"}}).encode()
                except (OSError, ValueError):
                    pass
                finally:
                    ledger.settle(usage,start,status,model,fingerprint)
                self.respond(status,body)

        self.server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.url = f"http://127.0.0.1:{self.server.server_port}/v1"

    def __enter__(self):
        self.thread.start()
        return self

    def __exit__(self, *args):
        self.server.shutdown()
        self.server.server_close()
        self.thread.join()
