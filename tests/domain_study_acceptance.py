"""Exercise all four study arms on both real pilot resource packs and upstream verifiers."""
import argparse
import json
import shlex
from pathlib import Path

from horizonrsi.domain_experience import PILOTS, checked_handoff, file_digest, plan, write_json
from horizonrsi.experience_study import run_cell
from tests.domain_runtime_smoke import mock_endpoint

# The fixture records the visibility it actually observes. Its output has no
# scientific significance and is never used as a target answer.
CHECK = """from pathlib import Path
import hashlib, json
workspace = Path('/app')
memo = workspace / 'handoff' / 'observation.json'
assert not Path('/tests/test.sh').exists() and not Path('/solution/solve.sh').exists()
if (workspace/'literature').is_dir():
    library = sorted(p for p in (workspace/'literature').rglob('*') if p.is_file())
    readings = len(library)
    assert readings
    result = {'readings': readings, 'first_reading_sha256': hashlib.sha256(library[0].read_bytes()).hexdigest()}
    if (workspace/'data').is_dir():
        import numpy, scipy
        data = sorted(p for p in (workspace/'data').rglob('*') if p.is_file())
        assert data
        result.update(observations=len(data), first_data_sha256=hashlib.sha256(data[0].read_bytes()).hexdigest())
    memo.write_text(json.dumps(result, sort_keys=True))
else:
    value = json.loads(memo.read_text()) if memo.exists() else {}
    marker = 'HORIZON' + '_TRANSFER_OBSERVED=' + ('practice' if 'observations' in value else 'reading' if value else 'empty')
    print(marker)
"""


def main(out, checkout, resources, receipts, pilots):
    out.mkdir(parents=True, mode=0o700, exist_ok=False)
    summary = []
    command = "python3 -c " + shlex.quote("exec(" + repr(CHECK) + ")")
    with mock_endpoint(command, duration=4) as model:
        for task in pilots:
            for arm in ("cold", "reading", "practice", "direct"):
                row = plan(task, arm, 0 if arm == "cold" else 2)
                path = run_cell(row, output=out, resources=resources, checkout=checkout, model=model,
                                backend="bwrap-diagnostic", fixture=90)
                r = json.loads(path.read_text())
                assert r["status"] == "scored" and r["kind"] == "synthetic_acceptance"
                assert r["stages"]["target"]["score"] == 0 and r["usage"]["cost_usd"] == 0
                root = path.parent
                state = checked_handoff(root / "frozen", r["snapshot_sha256"])
                handoff = json.loads((root / "target" / "record.json").read_text())["received_handoff"]
                assert handoff == {str(f.relative_to(state)):file_digest(f) for f in state.rglob("*") if f.is_file()}
                expected = arm if arm in ("reading", "practice") else "empty"
                if expected == "empty":
                    assert not handoff
                else:
                    prior = json.loads((root / "prior" / "record.json").read_text())
                    assert prior.get("score") is None and prior["rewards"] is None
                    assert set(prior["staged_resources"]) == ({"literature","data"} if arm == "practice" else {"literature"})
                    obs = json.loads((state/"observation.json").read_text())
                    assert obs["readings"] > 0 and (("observations" in obs) == (arm == "practice"))
                logs = list((root / "target" / "harbor" / "agent").rglob("trajectory*.json"))
                marker = "HORIZON_TRANSFER_OBSERVED=" + expected
                assert any(marker in log.read_text() for log in logs), "Fresh target did not observe expected state"
                summary.append({"task":task, "arm":arm, "prior_seconds":r["stages"].get("prior",{}).get("actual_seconds"),
                                "target_seconds":r["stages"]["target"]["actual_seconds"], "kind":r["kind"],
                                "actual_usage":r["usage"], "observed_state":expected,
                                "carried_files":len(handoff), "score":r["stages"]["target"]["score"],
                                "verifier_manifest":r["controls"]["verifier"], "status":"pass"})
                print(task, arm, "passed", flush=True)
                write_json(receipts, {"wall_seconds_per_2h_unit":90, "trials":summary})


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--output",type=Path,required=True)
    p.add_argument("--receipts",type=Path,required=True)
    p.add_argument("--checkout",type=Path,default=Path(".upstream/terminal-bench-science"))
    p.add_argument("--resources",type=Path,default=Path(".runtime/exp02_resources"))
    p.add_argument("--task", action="append",choices=PILOTS)
    a=p.parse_args()
    main(a.output.resolve(),a.checkout.resolve(),a.resources.resolve(),a.receipts.resolve(),a.task or PILOTS)
