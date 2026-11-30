"""Phenomena that can silently alter a budget contrast."""
import json
import tempfile
import unittest
from pathlib import Path
from analysis.scaling import prepare, summarize


class AnalysisTests(unittest.TestCase):
    def test_independent_cells_and_missing_denominators(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            template = dict(run_kind="experiment", task_id="example-a", study_digest="same-study",
                            control_digest="frozen-a", condition="native", repeat=1,
                            budget_seconds=7200, termination="normal", actual_seconds=60, score=.25)
            a, b = root/"a.json", root/"b.json"
            a.write_text(json.dumps(template))
            b.write_text(json.dumps(dict(template, task_id="example-b", control_digest="frozen-b",
                                         score=None, termination="infrastructure_error")))
            rows = prepare([a,b], {}, "experiment")
            group, = summarize(rows, ["condition"])
            self.assertEqual(group["mean_score"], .25)
            self.assertEqual((group["tasks"], group["tasks_scored"], group["runs_with_stop_observed"]), (2,1,1))
            with self.assertRaisesRegex(ValueError, "Duplicate"):
                prepare([a,a], {}, "experiment")
            b.write_text(json.dumps(dict(template, budget_seconds=14400, control_digest="changed-a")))
            with self.assertRaisesRegex(ValueError, "changed"):
                prepare([a,b], {}, "experiment")
