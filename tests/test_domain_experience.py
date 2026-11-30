import tempfile
import unittest
from pathlib import Path

from horizonrsi.domain_experience import checked_handoff, freeze, grid, inventory, plan, resource_manifest
from horizonrsi.experience_study import compatibility, stage_model, sum_usage
from analysis.domain_transfer import summarize


class DomainExperiment(unittest.TestCase):
    def test_independent_time_controls(self):
        rows = list(grid())
        self.assertEqual(len(rows), 96)
        self.assertEqual(len(list(grid(True))), 32)
        self.assertEqual(len({tuple(r.values()) for r in rows}), len(rows))
        for practice in (r for r in rows if r["arm"] == "practice"):
            args = practice["task"], practice["hours"]
            reading = plan(args[0], "reading", args[1])
            direct = plan(args[0], "direct", args[1])
            cold = plan(args[0], "cold", 0)
            self.assertEqual(practice["target_seconds"], cold["target_seconds"])
            self.assertEqual(practice["total_seconds"], direct["total_seconds"])
            self.assertEqual(practice["prior_seconds"], reading["prior_seconds"])
            model = {"trial_cap_usd": 12}
            cap = lambda n: float(stage_model(model, n)["trial_cap_usd"])
            self.assertEqual(cap(practice["prior_seconds"]) + cap(practice["target_seconds"]), cap(direct["target_seconds"]))
        with self.assertRaises(ValueError):
            plan(rows[0]["task"], "cold", 2)

    def test_snapshot_is_detached_and_verified(self):
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            source = base / "in"
            source.mkdir()
            (source/"notes").write_text("discard the original assumption")
            sha = freeze(source, base/"snap", {"cell": "test"})
            (source/"notes").write_text("edited after freeze")
            view = checked_handoff(base/"snap", sha)
            self.assertEqual((view/"notes").read_text(), "discard the original assumption")
            (view/"notes").write_text("changed")
            with self.assertRaises(ValueError):
                checked_handoff(base/"snap", sha)

    def test_empty_handoffs_and_unsafe_files(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            empty = root/"empty"
            empty.mkdir()
            sha = freeze(empty, root/"snapshot", {})
            self.assertEqual(inventory(checked_handoff(root/"snapshot", sha)), {})
            (empty/"pointer").symlink_to(root/"snapshot"/"manifest.json")
            with self.assertRaises(ValueError):
                freeze(empty, root/"other", {})
            self.assertFalse((root/"other").exists())

    def test_inputs_and_missing_usage(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            for name in ("data","literature"):
                (root/name).mkdir()
                (root/name/"source").write_text("x")
            self.assertEqual(len(resource_manifest(root)), 2)
            (root/"notes-to-evaluator").write_text("private")
            with self.assertRaises(ValueError):
                resource_manifest(root)
        self.assertIsNone(sum_usage([{"cost_usd":0.1},{}])["cost_usd"])
        self.assertEqual(sum_usage([{"api_calls":3},{"api_calls":2}])["api_calls"],5)


    def test_report_ignores_mock_and_preserves_failed_pairs(self):
        records = []
        task = "variable-star-vetting"
        for arm, hours, value, fingerprint in (("cold",0,0,"A"),("reading",2,0,"A"),("practice",2,1,"A"),("direct",2,1,"B")):
            records.append(dict(kind="scientific_trial", cell_id=arm, design=plan(task,arm,hours), controls={"model":"pinned"},
                                stages={"target":{"score":value,"system_fingerprints":[fingerprint]}},status="scored"))
        observed = summarize([*records,{"kind":"synthetic_acceptance"}])
        pairs = {r["comparison"]:r for r in observed["paired_comparisons"]}
        self.assertEqual(pairs["practice_minus_reading"]["difference"],1)
        self.assertIsNone(pairs["practice_minus_direct"]["difference"])
        self.assertEqual(observed["excluded"],{"non_scientific":1})
        records[1]["status"] = "failed"
        self.assertIsNone(next(r for r in summarize(records)["paired_comparisons"]
                               if r["comparison"]=="practice_minus_reading")["difference"])
        self.assertIn("infrastructure", compatibility([{"successful_api_calls":0}]))
