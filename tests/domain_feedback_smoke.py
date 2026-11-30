"""Exercise observation-dependent scientific follow-up on independent OGLE data with no model fees."""
import argparse
import base64
import hashlib
import json
from pathlib import Path
import re
import tarfile
import textwrap

from horizonrsi.domain_experience import checked_handoff, domain_spec, freeze, verify_pack
from horizonrsi.domain_runtime import run_practice, run_target
from tests.domain_runtime_smoke import mock_endpoint


def command_for(program):
    encoded = base64.b64encode(textwrap.dedent(program).encode()).decode()
    # Terminal echoes only base64, so it cannot produce a false-positive marker match.
    return f"""python3 -c "import base64;exec(base64.b64decode('{encoded}'))"\n"""


def answer(command=None):
    calls = [{"keystrokes": command, "duration": 1.0}] if command else []
    return {"analysis": "Inspect the most recent measurement.", "plan": "Record the evidence.",
            "commands": calls, "task_complete": command is None}


def observation(messages, tag):
    last = messages[-1]
    if last["role"] != "user" or not isinstance(last["content"], str):
        return None
    pattern = r"(?m)^" + re.escape(tag) + r" ([-+]?[0-9]+(?:\.[0-9]+)?)\s*$"
    match = re.search(pattern, last["content"])
    return float(match.group(1)) if match else None


class FeedbackStudy:
    def __init__(self, catalog):
        self.catalog = catalog
        self.measurement = self.followup = self.branch = None
        self.sent = False
        self.error = None

    def __call__(self, messages):
        if not self.sent:
            self.sent = True
            return answer(command_for(f"""
                from pathlib import Path
                import statistics
                lines = Path('/app/data/{self.catalog}').read_text().splitlines()
                value = statistics.median(float(x[33:44]) for x in lines)
                print('OBS_PERIOD', format(value, '.8f'))
            """))
        if self.error:
            return answer()
        if self.measurement is None:
            self.measurement = observation(messages, "OBS_PERIOD")
            if self.measurement is None:
                self.error = "First measurement missing from the terminal result."
                return answer()
            if self.measurement < 1.5:
                self.branch = "fraction_within_0.15_cycles_per_day_of_daily_sampling"
                calculation = "sum(abs(1.0 / float(x[33:44]) - 1) < 0.15 for x in lines) / len(lines)"
            else:
                self.branch = "median_amplitude_of_longer_half_mag"
                calculation = f"statistics.median(float(x[68:73]) for x in lines if float(x[33:44]) > {self.measurement} and x[68:73].strip() not in ('-', '---', ''))"
            return answer(command_for(f"""
                from pathlib import Path
                import json, statistics
                lines = Path('/app/data/{self.catalog}').read_text().splitlines()
                value = {calculation}
                note = dict(catalog='{self.catalog}', median_period_days={self.measurement},
                            question='{self.branch}', value=round(value, 8))
                Path('/app/handoff/finding.json').write_text(json.dumps(note, sort_keys=True))
                print('OBS_FOLLOWUP', format(value, '.8f'))
            """))
        if self.followup is None:
            self.followup = observation(messages, "OBS_FOLLOWUP")
            if self.followup is None:
                self.error = "Second measurement missing from the terminal result."
        return answer()


def run_case(out, checkout, resources, catalog):
    out.mkdir(parents=True, mode=0o700)
    research = FeedbackStudy(catalog)
    task = "variable-star-vetting"
    with mock_endpoint(observed_policy=research) as local_model:
        pre = run_practice(folder=out/"practice", resources=resources, scope=domain_spec(task)["scope"],
                           reading_only=False, seconds=90, model=local_model)
    assert research.error is None, research.error
    assert pre["successful_api_calls"] >= 4 and pre["tool_calls"] >= 2 and pre["cost_usd"] == 0
    assert pre["score"] is None and research.measurement is not None and research.followup is not None
    frozen = out / "frozen"
    key = freeze(out/"practice/handoff", frozen, {"fixture": "adaptive-ogle", "table": catalog})
    handoff = checked_handoff(frozen, key)
    note = (handoff/"finding.json").read_bytes()
    observed = json.loads(note)
    assert observed == dict(catalog=catalog, median_period_days=research.measurement,
                            question=research.branch, value=research.followup)
    with mock_endpoint("test ! -e /app/data/phot.tar.gz && test ! -e /app/literature && "
                       "test -f /root/data/target_1.csv && mkdir -p /logs/artifacts/research-notes && "
                       "cat /app/handoff/finding.json > /logs/artifacts/research-notes/copied-finding.json") as local_model:
        post = run_target(folder=out/"evaluation", checkout=checkout, task_id=task,
                          handoff=handoff, seconds=90, model=local_model)
    with tarfile.open(out/"evaluation/workspace.tgz") as archive:
        target_note = archive.extractfile("logs/artifacts/research-notes/copied-finding.json").read()
    assert target_note == note and post["received_handoff"].keys() == {"finding.json"}
    assert post["score"] == 0 and post["cost_usd"] == 0 and post["guest_payload_verified"]
    return dict(observed, practice_api_calls=pre["successful_api_calls"],
                evaluation_api_calls=post["successful_api_calls"], frozen_manifest_sha256=key,
                verified_note_sha256=hashlib.sha256(target_note).hexdigest(),
                native_target_reward=post["score"])


def main(out, checkout, resources):
    task = "variable-star-vetting"
    resource_lock = verify_pack(task, resources)
    entries = [run_case(out/name, checkout, resources, name) for name in ("cepF.dat", "cep1O.dat")]
    assert entries[0]["question"] != entries[1]["question"]
    return {"kind": "adaptive scripted participant, actual guest measurements, no paid model",
            "practice_data": "OGLE-IV Small Magellanic Cloud Cepheid catalogs, F and 1O",
            "resource_lock_sha256": resource_lock,
            "budget_seconds_per_stage": 90, "branch_threshold_days": 1.5, "runs": entries,
            "api_cost_usd": 0, "target_action": "read frozen finding; omit target answer (negative grading control)"}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--checkout", default=Path(".upstream/terminal-bench-science"), type=Path)
    parser.add_argument("--resources", default=Path(".runtime/exp02_resources/variable-star-vetting"), type=Path)
    args = parser.parse_args()
    print(json.dumps(main(args.output, args.checkout, args.resources), indent=2))
