import asyncio
import json
import tempfile
import unittest
import urllib.request
from pathlib import Path
from unittest.mock import patch
from threading import Thread
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from horizonrsi.adapter import prepare, BUDGETS, ITERATION_PROMPT
from horizonrsi.budget import Ledger, Relay
from horizonrsi.trial import with_deadline, normalize


class AdapterTest(unittest.TestCase):
    def test_prompt_budget_and_unchanged_verifier(self):
        with tempfile.TemporaryDirectory() as tmp:
            base=Path(tmp); src=base/"task"; src.mkdir()
            (src/"instruction.md").write_text("Observe the cells for 8 hours.\nYou have 28800 seconds to complete this task.")
            (src/"task.toml").write_text("[agent]\ntimeout_sec = 28800.0\n[verifier]\ntimeout_sec=120\n")
            (src/"test.sh").write_bytes(b"verifier")
            for hours in BUDGETS:
                for c in ("native","horizonrsi"):
                    run=base/f"{hours}{c}"; run.mkdir()
                    task=run/"task"
                    cfg=prepare(src,task,hours*3600,c)
                    prompt=(task/"instruction.md").read_text()
                    self.assertEqual(prompt.count("seconds to complete this task"),1)
                    self.assertIn(f"You have {hours*3600} seconds",prompt)
                    self.assertIn("cells for 8 hours",prompt)
                    self.assertEqual(ITERATION_PROMPT in prompt,c=="horizonrsi")
                    self.assertEqual(cfg["agent"]["timeout_sec"],hours*3600)
                    self.assertEqual(cfg["verifier"]["timeout_sec"],120)
                    self.assertEqual((task/"test.sh").read_bytes(),b"verifier")

    def test_missing_reward_stays_missing(self):
        with tempfile.TemporaryDirectory() as tmp:
            r=normalize({}, {}, Path(tmp), {})
            self.assertIsNone(r["score"])
            self.assertEqual(r["termination"],"infrastructure_error")


class BudgetTest(unittest.TestCase):
    def test_host_relay_and_conservative_cap(self):
        received=[]
        class Endpoint(BaseHTTPRequestHandler):
            def log_message(self,*args): pass
            def do_POST(self):
                payload=json.loads(self.rfile.read(int(self.headers["Content-Length"])))
                received.append(payload)
                body=json.dumps({"model":"v-test","usage":{"prompt_tokens":50,"completion_tokens":10}}).encode()
                self.send_response(200); self.send_header("Content-Length",str(len(body))); self.end_headers()
                self.wfile.write(body)
        vendor=ThreadingHTTPServer(("127.0.0.1",0), Endpoint)
        thread=Thread(target=vendor.serve_forever); thread.start()
        try:
            conf=dict(context_tokens=100,provider_max_input_tokens=100,max_output_tokens=20,input_usd_per_million=1,
                output_usd_per_million=1,trial_cap_usd=0.00013,model_id="v-test",
                base_url=f"http://127.0.0.1:{vendor.server_port}/v1",api_key_env="HORIZONRSI_TEST_KEY")
            with patch.dict("os.environ",{"HORIZONRSI_TEST_KEY":"test-synthetic"}),Relay(conf) as relay:
                req=urllib.request.Request(relay.url+"/chat/completions",json.dumps({"model":"v-test","max_tokens":80}).encode(),
                    {"Authorization":"Bearer "+relay.token})
                with urllib.request.urlopen(req) as result: self.assertEqual(result.status,200)
                with self.assertRaises(urllib.error.HTTPError): urllib.request.urlopen(req)
                self.assertTrue(relay.ledger.denied)
                self.assertEqual(len(received),1)
                self.assertEqual(received[0]["max_tokens"],20)
                self.assertEqual(float(relay.ledger.used),.00006)
        finally:
            vendor.shutdown(); vendor.server_close(); thread.join()

    def test_provider_limit_distinct_from_experiment_limit(self):
        conf = dict(context_tokens=100, provider_max_input_tokens=1000, max_output_tokens=20,
                    input_usd_per_million=1, output_usd_per_million=1, trial_cap_usd=.00015)
        self.assertFalse(Ledger(conf).acquire())
        conf["trial_cap_usd"] = 1
        ledger = Ledger(conf)
        self.assertTrue(ledger.acquire())
        ledger.settle({"prompt_tokens":1001,"completion_tokens":1},0,200,"v")
        self.assertTrue(ledger.provider_bound_violation)
        self.assertFalse(ledger.acquire())
        conf["provider_max_input_tokens"] = 90
        with self.assertRaises(ValueError): Ledger(conf)

    def test_unknown_usage_keeps_reservation(self):
        ledger=Ledger(dict(context_tokens=100,provider_max_input_tokens=100,max_output_tokens=20,input_usd_per_million=1,
                      output_usd_per_million=1,trial_cap_usd=.00012))
        self.assertTrue(ledger.acquire())
        ledger.settle(None,0,502,None)
        self.assertFalse(ledger.acquire())


class DeadlineTest(unittest.IsolatedAsyncioTestCase):
    async def test_timeout_before_collection(self):
        sequence=[]
        async def task(**kw):
            self.assertIn("deadline",kw["instruction"])
            sequence.append("save"); await asyncio.sleep(3); sequence.append("late result")
        async def freeze(): sequence.append("freeze")
        clock={}
        with self.assertRaises(TimeoutError):
            await with_deadline(task,.02,clock,"Example",None,None,freeze)
        self.assertEqual(sequence,["save","freeze"])
        self.assertLess(clock["active_seconds"],1)
        self.assertTrue(clock["collection_boundary_ok"])
