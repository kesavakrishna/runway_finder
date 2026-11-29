"""
Tests for eval_report.py's scoring, with a fake report writer (no LLM).
Run from the project folder:
    python -m unittest discover tests -v
"""
import os
import sys
import unittest
from unittest import mock

import pandas as pd

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

import eval_report as ev  # noqa: E402
import site_report as sr  # noqa: E402

SITES = pd.read_csv(os.path.join(ROOT, "tests", "fixtures", "sites_for_report.csv"))


class Scoring(unittest.TestCase):
    def test_a_report_is_scored_with_the_projects_own_checks(self):
        report = "Rank 3 has the farthest turbine (9,648 m).\n\n" + sr.NO_THINKING_NOTE
        with mock.patch.object(sr, "write_sections", return_value=report):
            run, text = ev.score_run(SITES, {}, "")
        self.assertEqual((run["wrong_comparisons"], run["fallbacks"]), (1, 1))
        self.assertEqual(text, report)

    def test_a_failed_run_counts_as_a_failure_not_a_gap(self):
        with mock.patch.object(sr, "write_sections", side_effect=SystemExit("ran out of room")):
            run, text = ev.score_run(SITES, {}, "")
        self.assertIn("ran out of room", run["failed"])
        summary = ev.summarize([run, {"wrong_comparisons": 2, "unverified_numbers": 0, "fallbacks": 0,
                                      "seconds": 40}])
        self.assertEqual((summary["runs"], summary["failures"]), (2, 1))
        self.assertEqual(summary["wrong_comparisons"], {"mean": 2.0, "min": 2, "max": 2})


class Saving(unittest.TestCase):
    def test_saving_keeps_every_earlier_result(self):
        # A bug once opened the file for writing before reading it, which wiped every earlier eval.
        import tempfile
        path = os.path.join(tempfile.mkdtemp(), "results.json")
        result = {"label": "x", "model": "m", "lessons": [], "summary": {"runs": 1, "failures": 0}}
        with mock.patch.object(ev, "RESULTS_FILE", path), mock.patch.object(ev.change_log, "record"):
            ev.save({**result, "label": "first"})
            ev.save({**result, "label": "second"})
            self.assertEqual([r["label"] for r in ev.previous_results()], ["first", "second"])


if __name__ == "__main__":
    unittest.main(verbosity=2)
